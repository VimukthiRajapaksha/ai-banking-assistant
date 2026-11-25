"""FastAPI app: the conversational /chat endpoint.

The caller presents a token scoped to this agent's API. That token is exchanged
-- non-interactively, presenting this agent's own actor_token -- for one scoped
to the MCP server, carrying `sub` = the end user and `act.sub` = this agent.
There is no browser redirect and no authorization prompt on this leg; see
identity/token_exchange.py.

The bank's own authorization (handled inside the MCP server) still uses the
return-a-link-and-continue pattern: the user completes it in their browser and
the next message proceeds, rather than this service blocking or polling.

Assumes /chat sits behind a security gateway that has already validated the
caller's token; this agent does not re-verify it, but it does need the raw token
to use as the exchange's subject.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from opentelemetry import trace
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import ModelRequest, ModelResponse, ToolCallPart, ToolReturnPart, UserPromptPart
from pydantic_graph import End
from starlette.requests import Request

from ai_banking_agent.chat_agent import build_chat_agent, parse_plan, strip_plan
from ai_banking_agent.identity.jwt_utils import decode_claims
from ai_banking_agent.identity.self_auth import AgentIdentity, AgentSelfAuthError
from ai_banking_agent.identity.token_exchange import (
    DelegatedExchangeError,
    exchange_for_mcp_token,
)
from ai_banking_agent.identity.token_verifier import CustomerTokenVerifier
from ai_banking_agent.mcp_client import ConsentRequired, call_tool, turn_connection
from ai_banking_agent.security import build_router as build_security_router
from ai_banking_agent.sessions import ChatTurn, ElicitationResponse, SessionStore, TurnInProgress, TurnStore
from ai_banking_agent.settings import get_settings
from ai_banking_agent.telemetry import hold_turn_for_answer, instrument_app, record_turn, release_turn

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


class ElicitationAnswer(BaseModel):
    """The user's answer to a consent form, relayed verbatim to the MCP server."""

    key: str
    action: str = "accept"
    content: dict | None = None


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str | None = None
    elicitation_response: ElicitationAnswer | None = None


class ConsentForm(BaseModel):
    key: str
    message: str
    # The consent record awaiting the user's approval. The frontend approves it
    # directly against the consent service under the user's own identity --
    # neither this agent nor the MCP server may approve on their behalf.
    consent_id: str | None = None
    schema_: dict = Field(default_factory=dict, alias="schema")

    model_config = {"populate_by_name": True}


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    status: str  # "ok" | "awaiting_consent"
    # Set when status is awaiting_consent -- the form the UI should render.
    elicitation: ConsentForm | None = None


class TurnResponse(ChatResponse):
    """A background turn, as a polling client sees it.

    While the turn runs, `status` is "running" and `reply` is empty; once it
    is done, the fields are exactly the ChatResponse the turn produced.
    """

    turn_id: str
    reply: str = ""
    status: str  # "running" | "ok" | "awaiting_consent"
    # The turn's steps so far, oldest first: each tool call, by the tool's
    # title. Shown while the turn runs.
    progress: list[str] = Field(default_factory=list)


def _wants_async(request: Request) -> bool:
    """Whether the client asked for the turn to run in the background.

    `Prefer: respond-async` (RFC 7240): a client that can poll asks for it, and
    every other client keeps the plain request-response /chat. Opt-in, so the
    synchronous contract is unchanged for anyone who does not ask.
    """
    preferences = request.headers.get("prefer", "")
    return any(p.strip().lower() == "respond-async" for p in preferences.split(","))


def _root_cause(exc: BaseException) -> BaseException:
    """The innermost real exception inside an ExceptionGroup.

    The MCP SDK runs its transport inside an anyio task group, so any transport
    failure surfaces as an ExceptionGroup whose str() is the useless
    "unhandled errors in a TaskGroup (1 sub-exception)" -- identical whether
    the server is unreachable, the TLS handshake failed, or the stream dropped
    mid-call. The cause is one level down, and nobody was looking.
    """
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return exc


def _user_facing(exc: BaseException) -> str:
    """What to tell the customer.

    A connection failure means the request never ran, and saying so matters
    most when the request was a payment: "something went wrong" leaves them
    unsure whether money moved.
    """
    if isinstance(exc, httpx.TransportError | ConnectionError):
        return "I can't reach the banking service right now, so nothing was done. Please try again in a moment."
    return f"Sorry, something went wrong: {exc}"


def _bearer_token(request: Request) -> str:
    """The caller's token, used as the subject of the delegated exchange.

    Not verified here -- the gateway in front of this service has already done
    that -- but its absence is a client error worth failing loudly on rather
    than discovering as a confusing exchange failure.

    Behind AMP's JWT security the gateway removes `Authorization` and forwards
    the validated token as `x-forwarded-authorization` instead, so that header
    is read first.
    """
    header = request.headers.get("x-forwarded-authorization") or request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    return token


async def _run_turn(chat_agent, message: str | None, runtime, history=None):
    """One agent turn, driven a node at a time so the turn's tool plan can be
    read off the model response *before* its tool calls run.

    That ordering is the reason this is not a plain `chat_agent.run(...)`: the
    first tool call is what asks the MCP server for consent, and the server
    must already know the full set of tools the turn needs or the customer is
    prompted once per tool. `run()` is itself `async with self.iter(...)`
    driving `next()` (pydantic_ai/agent/abstract.py), so the run span,
    capability hooks and message history are identical either way.
    """
    history = runtime.message_history if history is None else history
    async with chat_agent.iter(message, message_history=history, deps=runtime) as run:
        node = run.next_node
        while not isinstance(node, End):
            # A capability may short-circuit the run, leaving a result with
            # nodes still pending; mirrors what Agent.run() does.
            if run.result is not None:
                break
            # Only until a tool has succeeded: from then on consent exists and
            # a plan changes nothing.
            if runtime.needs_plan and Agent.is_call_tools_node(node):
                runtime.planned_tools = parse_plan(node.model_response, (t.name for t in runtime.mcp_tools))
                logger.debug("Planned tools: %s", runtime.planned_tools or "(none)")
            node = await run.next(node)
    assert run.result is not None, "the agent run did not finish"
    return run.result


async def _resume_turn(chat_agent, server_url: str, message: str, tool: str, runtime):
    """Finish a turn that stopped for the customer's answer to a form.

    The tool that raised the form is called again straight away, with the
    arguments it was raised for and the answer: the model already chose that
    call, so asking it to choose again cost a full model round trip on every
    approval. The model is then run once, on a history that holds the
    question, that tool call and its result, to write the reply -- or to call
    further tools, as in any turn.
    """
    arguments = dict(runtime.pending_arguments.get(tool) or {})
    runtime.report(runtime.tool_label(tool))
    output = await call_tool(server_url, tool, runtime)
    call_id = f"resume-{secrets.token_hex(8)}"
    history = [
        *runtime.message_history,
        ModelRequest(parts=[UserPromptPart(content=message)]),
        ModelResponse(parts=[ToolCallPart(tool_name=tool, args=arguments, tool_call_id=call_id)]),
        ModelRequest(parts=[ToolReturnPart(tool_name=tool, content=output, tool_call_id=call_id)]),
    ]
    return await _run_turn(chat_agent, None, runtime, history=history)


def build_app() -> FastAPI:
    settings = get_settings()
    agent_identity = AgentIdentity(settings.identity)
    chat_agent = build_chat_agent(
        settings.llm.model,
        settings.llm.anthropic_api_key.get_secret_value(),
        str(settings.mcp.server_url),
        settings.llm.base_url,
        settings.llm.api_key_header,
    )
    session_store = SessionStore()
    turn_store = TurnStore()
    # Strong references to running background turns: the event loop keeps
    # only weak ones, so an unreferenced task can be collected mid-turn.
    background_turns: set[asyncio.Task] = set()

    app = FastAPI(title="AI Banking Agent")
    # Every inbound request and outbound httpx call becomes a span, with
    # traceparent propagated, so the trace spans all three services.
    instrument_app(app)

    # The UI calls /chat directly from the browser (Bearer token, JSON body),
    # which requires a CORS preflight to succeed -- without this, the
    # frontend's fetch() is blocked before the request is ever sent.
    origin = urlparse(str(settings.frontend.origin))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[f"{origin.scheme}://{origin.netloc}"],
        allow_methods=["GET", "POST"],
        # traceparent/baggage are sent by the browser on every call, so they
        # must be allowed here or the preflight fails and the request never
        # reaches this service -- which shows up as an opaque NetworkError in
        # the UI, with nothing logged here to explain it.
        allow_headers=["Authorization", "Content-Type", "Prefer", "traceparent", "tracestate", "baggage"],
        expose_headers=["Location", "Preference-Applied"],
    )

    # Passkey enrolment. Separate module because it is the one thing here that
    # verifies the customer's token rather than forwarding it -- see
    # security.py for why that distinction matters.
    app.include_router(
        build_security_router(
            verifier=CustomerTokenVerifier(
                jwks_uri=settings.identity.jwks_uri,
                issuer=settings.identity.issuer,
                audience=settings.security.audience,
            ),
            thunder_base_url=settings.identity.base_url,
            application_id=settings.security.application_id,
            flow_secret=settings.security.flow_secret.get_secret_value(),
            # ID tokens are issued to the portal, so that is the audience they
            # must carry to be believed.
            portal_client_id=settings.security.portal_client_id,
            max_auth_age_seconds=settings.security.max_auth_age_seconds,
        )
    )

    def _subject(subject_token: str) -> str:
        # Unverified decode: the gateway in front of this service has already
        # validated the signature. Used only to bind the session to an identity,
        # never to make an authorization decision.
        subject = decode_claims(subject_token).get("sub") or ""
        if not subject:
            raise HTTPException(status_code=401, detail="Token has no subject")
        return subject

    def _session(session_id: str, subject: str):
        try:
            return session_store.get_or_create(session_id, subject)
        except PermissionError:
            logger.warning("Rejected session replay under a different subject")
            raise HTTPException(status_code=403, detail="Session does not belong to this user") from None

    async def _answer(req: ChatRequest, subject_token: str) -> ChatResponse:
        """Run one turn and record it on the current span."""
        response = await _chat(req, subject_token)
        record_turn(req.message or "", response.reply, final=response.status != "awaiting_consent")
        if response.status == "awaiting_consent":
            hold_turn_for_answer()
        else:
            release_turn()
        return response

    async def _run_in_background(turn: ChatTurn, runtime, req: ChatRequest, subject_token: str) -> None:
        """Run a turn to completion and park its response for the poller.

        Its own span: the request that started it has already answered, and
        the turn's model and tool calls should hang under something that
        lasts as long as they do. The task inherits the request's trace
        context, so the span joins the same trace.
        """
        runtime.progress = turn.progress
        with tracer.start_as_current_span("chat turn"):
            try:
                response = await _answer(req, subject_token)
            except HTTPException as exc:
                response = ChatResponse(session_id=turn.session_id, reply=str(exc.detail), status="ok")
            except Exception as exc:
                cause = _root_cause(exc)
                logger.warning("background turn failed: %s: %s", type(cause).__name__, cause, exc_info=cause)
                response = ChatResponse(session_id=turn.session_id, reply=_user_facing(cause), status="ok")
            finally:
                runtime.progress = None
        turn.finish(response)

    @app.post(
        "/chat",
        response_model=ChatResponse,
        responses={202: {"model": TurnResponse, "description": "Turn started in the background (Prefer: respond-async)"}},
    )
    async def chat(req: ChatRequest, request: Request):
        subject_token = _bearer_token(request)
        if not _wants_async(request):
            return await _answer(req, subject_token)

        # Everything that can refuse the request is checked before the turn
        # starts, so a refusal is an HTTP status, not a turn that fails later.
        session_id = req.session_id or secrets.token_urlsafe(16)
        subject = _subject(subject_token)
        runtime = _session(session_id, subject)
        try:
            turn = turn_store.start(session_id, subject)
        except TurnInProgress:
            raise HTTPException(status_code=409, detail="A turn is already running in this session") from None

        task = asyncio.create_task(
            _run_in_background(turn, runtime, req.model_copy(update={"session_id": session_id}), subject_token)
        )
        background_turns.add(task)
        task.add_done_callback(background_turns.discard)
        logger.info("Chat turn started in the background")
        body = TurnResponse(turn_id=turn.turn_id, session_id=session_id, status="running")
        return JSONResponse(
            status_code=202,
            content=body.model_dump(by_alias=True),
            headers={"Location": f"/chat/turns/{turn.turn_id}", "Preference-Applied": "respond-async"},
        )

    @app.get("/chat/turns/{turn_id}", response_model=TurnResponse)
    async def chat_turn(turn_id: str, request: Request) -> TurnResponse:
        """The state of a background turn: running, or its finished response."""
        turn = turn_store.get(turn_id, _subject(_bearer_token(request)))
        if turn is None:
            raise HTTPException(status_code=404, detail="No such turn")
        if turn.running:
            return TurnResponse(
                turn_id=turn.turn_id, session_id=turn.session_id, status="running", progress=list(turn.progress)
            )
        done: ChatResponse = turn.response
        return TurnResponse(
            turn_id=turn.turn_id,
            session_id=done.session_id,
            reply=done.reply,
            status=done.status,
            elicitation=done.elicitation,
            progress=list(turn.progress),
        )

    async def _chat(req: ChatRequest, subject_token: str) -> ChatResponse:
        session_id = req.session_id or secrets.token_urlsafe(16)
        logger.info("Chat request received")
        runtime = _session(session_id, _subject(subject_token))

        answered_tool = None
        if req.elicitation_response is not None:
            # Routed to the tool that raised this form. Without that, a turn
            # with two outstanding forms delivers the answer to whichever tool
            # the model happens to call first.
            answered_tool = runtime.elicitation_tool.get(req.elicitation_response.key)
            if answered_tool is None:
                logger.warning("Ignoring an answer to a form this session did not ask for")
            else:
                runtime.pending_elicitation[answered_tool] = ElicitationResponse(
                    key=req.elicitation_response.key,
                    action=req.elicitation_response.action,
                    content=req.elicitation_response.content,
                )

        async with runtime.turn_lock:
            if not req.message:
                return ChatResponse(
                    session_id=session_id,
                    reply="Hi! I can help with your bank account -- what would you like to know?",
                    status="ok",
                )

            # Delegation: obtain (or refresh) a token this agent can present to
            # the MCP server on the user's behalf. Non-interactive, so it costs
            # the user nothing and needs no prompt.
            if runtime.needs_delegated_token():
                try:
                    actor_token = await agent_identity.get_actor_token()
                    # Kept for the MCP server: it cannot build the three-level
                    # act chain without a token issued to this agent.
                    runtime.actor_token = actor_token
                    runtime.delegated_token = await exchange_for_mcp_token(
                        token_endpoint=settings.identity.token_endpoint,
                        client_id=settings.identity.client_id,
                        client_secret=settings.identity.client_secret.get_secret_value(),
                        subject_token=subject_token,
                        actor_token=actor_token,
                        audience=settings.mcp.audience,
                        scope=settings.mcp.scopes,
                    )
                except AgentSelfAuthError as exc:
                    logger.exception("agent self-auth failed")
                    return ChatResponse(
                        session_id=session_id, reply=f"Agent is unable to authenticate itself: {exc}", status="ok"
                    )
                except DelegatedExchangeError as exc:
                    logger.exception("delegated token exchange failed")
                    return ChatResponse(
                        session_id=session_id, reply=f"Agent is unable to act on your behalf: {exc}", status="ok"
                    )

            try:
                async with turn_connection(str(settings.mcp.server_url), runtime):
                    if answered_tool is not None:
                        result = await _resume_turn(
                            chat_agent, str(settings.mcp.server_url), req.message, answered_tool, runtime
                        )
                    else:
                        result = await _run_turn(chat_agent, req.message, runtime)
            except ConsentRequired as exc:
                logger.info("Consent required for this request")
                runtime.elicitation_tool[exc.key] = exc.tool
                return ChatResponse(
                    session_id=session_id,
                    reply=exc.message,
                    status="awaiting_consent",
                    elicitation=ConsentForm(
                        key=exc.key, message=exc.message, schema=exc.schema,
                        consent_id=exc.consent_id,
                    ),
                )
            except Exception as exc:
                cause = _root_cause(exc)
                # Log the unwrapped cause: the group itself names no host, no
                # port and no error code, so the log was as opaque as the reply.
                logger.warning("agent turn failed: %s: %s", type(cause).__name__, cause, exc_info=cause)
                return ChatResponse(session_id=session_id, reply=_user_facing(cause), status="ok")

            runtime.message_history = result.all_messages()
            return ChatResponse(session_id=session_id, reply=strip_plan(result.output), status="ok")

    return app


app = build_app()
