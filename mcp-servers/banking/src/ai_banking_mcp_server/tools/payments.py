"""The make_payment tool: show the payment, then approve it with a passkey.

A payment is the one thing here that moves money, so it is the one thing that
needs both of these from the customer, at the same moment:

  * **Is THIS the payment you meant?** The beneficiary and their account, the
    amount with its currency, the reason and the funding account, shown
    together on one card.
  * **Are you actually here?** A passkey step-up, driven by this server against
    ThunderID (outbound/stepup.py).

They are one answer, not two. The card carries the step-up's WebAuthn challenge,
and pressing Approve is what opens the device prompt; the approval and the
signed response come back together. So the customer authenticates after seeing
the payment, with the press that approves it -- and the prompt opens from a real
click, which browsers that only allow WebAuthn from a user gesture (Safari)
require. An earlier version asked for the passkey first and showed the card
afterwards; a prompt opened a round trip after the click had no gesture behind
it.

Two rounds of the MCP multi-round-trip pattern: the card is an
`InputRequiredResult`, and the client calls the same tool again with the answer.
`request_state` carries what this server needs from the first round -- the
step-up execution, when the card was issued, and the payee details it showed;
the SDK seals it and binds it to this tool, these arguments and this principal,
so none of it can be edited or replayed onto another payment. The `stage` inside
is ours: the SDK pins which REQUEST an answer belongs to, not which question.

The challenge lives for two minutes in ThunderID (its passkey session TTL), so a
card approved later than that is not submitted: the customer gets the same
payment on a fresh card instead of a failure.

The funding account is chosen on the card. The model can only suggest one
(`pay_from`, the customer's own words), which preselects an account only when
exactly one of theirs matches; the customer sees it and can change it, and the
answer is checked against their own accounts before anything moves.

What binds the payment executed to what was approved is this server: payee,
amount and reason come from the tool arguments the sealed state is bound to,
the account from the customer's answer. The consent created at the end records
the approval for the customer's consent portal and the audit trail; nothing
downstream enforces it yet.
"""

from __future__ import annotations

import json
import logging
import re
import time
from decimal import Decimal, InvalidOperation
from typing import Annotated

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import (
    ElicitRequest,
    ElicitRequestFormParams,
    InputRequiredResult,
    ToolAnnotations,
)
from pydantic import Field

from ai_banking_mcp_server.outbound.actor_chain import ActorChain, ActorChainError
from ai_banking_mcp_server.outbound.client import BankApiError
from ai_banking_mcp_server.outbound.consent import ConsentClient, ConsentServiceError
from ai_banking_mcp_server.outbound.oauth import BankToken
from ai_banking_mcp_server.outbound.payments import execute_payment
from ai_banking_mcp_server.outbound.stepup import (
    StepUpClient,
    NoPasskeyError,
    StepUpError,
    StepUpState,
    assertion_subject,
    authenticators,
)
from ai_banking_mcp_server.outbound.token_exchange import (
    BankTokenExchangeError,
    exchange_for_bank_token,
)
from ai_banking_mcp_server.settings import Settings
from ai_banking_mcp_server.state import (
    BankTokenCache,
    SessionKeyError,
    SessionLocks,
    session_key,
)
from ai_banking_mcp_server.tools import messages
from ai_banking_mcp_server.tools.catalog import CATALOG, MAKE_PAYMENT
from ai_banking_mcp_server.tools.results import Payment

logger = logging.getLogger(__name__)
audit = logging.getLogger("ai_banking_mcp_server.audit")

#: The one question this tool asks: approve this payment, with a passkey.
AUTHORIZATION_KEY = "payment_authorization"

#: How long after the card is issued its passkey challenge is still worth
#: submitting. ThunderID keeps a passkey challenge for 120 s
#: (`sessionTTLSeconds`, authn/passkey/session.go); the margin covers the
#: round trip from the customer's click to here.
CHALLENGE_WINDOW_SECONDS = 105

#: Reserved property carrying the WebAuthn options for the browser to sign when
#: the customer presses Approve.
#: Elicitation schemas are normalised on the wire -- only `type`, `title`,
#: `description` and `default` survive on a property -- so the challenge travels
#: as a property default, which is the one field big enough and left alone.
PASSKEY_CHALLENGE_KEY = "passkey_challenge"

#: Property the browser puts the signed WebAuthn assertion back into.
PASSKEY_RESPONSE_KEY = "passkey_response"

#: Errors the model reads when a payment stops short. Each says that no money
#: moved, because "did it go through?" is the first thing a customer asks, and
#: what to do next, because a reflexive retry here is a second payment.
PAYMENT_DECLINED = (
    "No payment was made: the customer cancelled it. Acknowledge that, and do not call "
    "make_payment again unless they ask for a new payment."
)
PASSKEY_REQUIRED = (
    "No payment was made: payments need a passkey and the customer has not set one up on this device. "
    "Do not retry. Tell them to sign out, choose \"Sign in with a passkey\" on the sign-in page, then "
    "\"Set up a passkey on this device\", and ask for the payment again."
)
PAYMENT_SERVICE_DOWN = (
    "No payment was made: the bank's payment approval service could not be reached. This is temporary. "
    "Tell the customer to try again in a few minutes; do not retry in this turn."
)
PAYEE_CHANGED = (
    "No payment was made: the payee's saved details changed after the customer was shown them. Tell the "
    "customer, and if they still want the payment, call make_payment again so they can check the new details."
)
PAYMENT_APPROVAL_STALE = (
    "No payment was made: the approval for this payment expired or no longer matches it. Tell the "
    "customer, and if they still want the payment, call make_payment again to start a fresh approval."
)


def _answer(ctx: Context, key: str) -> dict | None:
    """The customer's answer to `key`, if this call carries one.

    Read off the request, never from a tool argument: the elicitation channel
    is the one path into this tool the model cannot write to, which is what
    makes an answer here evidence of what the customer chose.
    """
    responses = getattr(ctx, "input_responses", None) or {}
    response = responses.get(key)
    if response is None:
        return None
    return {"action": getattr(response, "action", None), "content": getattr(response, "content", None)}


def _stage(ctx: Context) -> dict:
    """Which question is outstanding, from the echoed requestState.

    Sealed and bound by the SDK to this tool, these arguments and this
    principal, so it cannot be edited, replayed onto another payment, or lifted
    from another customer's call. The `stage` inside is ours: the SDK pins
    which REQUEST an answer belongs to, not which of our questions.
    """
    state = getattr(ctx, "request_state", None)
    if not isinstance(state, str) or not state:
        return {}
    try:
        parsed = json.loads(state)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _identity() -> tuple[str, str, str, str, list[str]]:
    token = get_access_token()
    if token is None or not token.subject:
        raise SessionKeyError("No authenticated subject on this request.")
    claims = getattr(token, "claims", None) or {}
    actor = (claims.get("act") or {}).get("sub") or "-"
    client_id = claims.get("azp") or token.client_id or ""
    # The step-up identifies the customer to ThunderID by username, and this is
    # the only trustworthy source for it.
    username = claims.get("username") or claims.get("email") or ""
    return token.subject, actor, client_id, username, list(token.scopes or [])


def _last_four(number: object) -> str:
    """`••••4417`: enough to tell accounts apart, not enough to reuse."""
    digits = str(number or "").strip()
    return f"\u2022\u2022\u2022\u2022{digits[-4:]}" if len(digits) >= 4 else ""


def _account_label(account: dict) -> str:
    """How one funding account reads on the approval card: name, masked number, balance."""
    name = " ".join(filter(None, [account.get("name") or "Account", _last_four(account.get("accountNumber"))]))
    balance = account.get("balance")
    if not isinstance(balance, int | float):
        return name
    currency = account.get("currency")
    shown = f"{currency} {balance:,.2f}" if currency else f"{balance:,.2f}"
    return f"{name} (balance {shown})"


#: Words in "pay it from my savings account" that name no account.
_FILLER = {"my", "the", "a", "an", "account", "from", "use", "using", "pay", "with", "our"}


def preselected_account(accounts: list[dict], pay_from: str) -> str:
    """The account the customer named, if exactly one matches; otherwise the first.

    Only a preselection: the customer sees it on the approval card and can pick
    another. Matched here, against the customer's own accounts, rather than
    taken as an id from the model, so "savings" can only ever select one of
    their accounts and an ambiguous word selects nothing in particular.
    """
    if not accounts:
        return ""
    words = [w for w in pay_from.lower().replace("-", " ").split() if w not in _FILLER]
    if words:
        matches = [
            a for a in accounts
            if all(w in f"{a.get('name', '')} {a.get('type', '')}".lower().replace("-", " ") for w in words)
        ]
        if len(matches) == 1:
            return str(matches[0].get("id", ""))
    return str(accounts[0].get("id", ""))


def _authorization_form(
    *, payee: str, amount: str, reason: str, accounts: list[dict], state: dict,
    passkey_challenge: str, saved_payee: dict | None = None, pay_from: str = "",
    selected: str = "", notice: str = "",
) -> InputRequiredResult:
    """The payment itself, stated in full, for the customer to approve with a passkey.

    Everything they are agreeing to is on this one card -- who is paid, from
    where, how much, what for. The funding account is a choice here rather than
    a tool argument for the same reason the amount is shown rather than
    summarised: this is the screen the customer is accountable to.

    The card also carries the step-up's WebAuthn challenge. The client signs it
    when the customer presses Approve and returns the signature with the
    approval. `selected` keeps the account the customer had already picked when
    a card is reissued; `notice` says why it was.
    """
    saved_payee = saved_payee or {}
    # The payment's currency is the payee's; the funding account's is the
    # fallback when the payee record could not be read.
    currency = saved_payee.get("currency") or next((a.get("currency") for a in accounts if a.get("currency")), "")
    shown_amount = f"{currency} {amount}" if currency else amount
    properties: dict = {"beneficiary": {"type": "string", "title": "Pay to", "default": payee}}
    # Which account the money goes to, so two payees with the same name, or a
    # look-alike, can be told apart. Masked: the last four digits are enough.
    payee_account = " \u00b7 ".join(filter(None, [saved_payee.get("bank"), _last_four(saved_payee.get("accountNumber"))]))
    if payee_account:
        properties["beneficiary_account"] = {"type": "string", "title": "Payee account", "default": payee_account}
    properties["amount_due"] = {"type": "string", "title": "Amount", "default": shown_amount}
    if reason:
        properties["reason"] = {"type": "string", "title": "Payment for", "default": reason}
    properties["accountId"] = {
        "type": "string",
        "title": "Pay from",
        # "id: label" entries joined by " · " -- the portal splits on exactly
        # that to build the account choices, so only the label is wording.
        "description": " · ".join(
            f"{a.get('id')}: {_account_label(a)}" for a in accounts
        ) or "The account this payment will be taken from.",
        "default": selected if any(str(a.get("id")) == selected for a in accounts)
        else preselected_account(accounts, pay_from),
    }
    properties["approve"] = {
        "type": "boolean",
        "title": f"Pay {shown_amount} to {payee}",
        "description": "This approves this one payment only.",
        "default": True,
    }
    properties[PASSKEY_CHALLENGE_KEY] = {
        "type": "string",
        "title": "Confirm it's you",
        "description": "When you approve, use your fingerprint, face or screen lock when your device asks.",
        "default": passkey_challenge,
    }
    properties[PASSKEY_RESPONSE_KEY] = {
        "type": "string",
        "title": "Device confirmation",
        "description": "Your browser fills this in when you approve.",
    }
    message = f"Please check the details and approve this payment of {shown_amount} to {payee}."
    return InputRequiredResult(
        input_requests={AUTHORIZATION_KEY: ElicitRequest(params=ElicitRequestFormParams(
            message=f"{notice} {message}" if notice else message,
            requested_schema={"type": "object", "properties": properties,
                              "required": ["approve", "accountId", PASSKEY_RESPONSE_KEY]}))},
        request_state=json.dumps(state),
    )


async def _bank_token(
    *, settings: Settings, actor_chain: ActorChain, ctx: Context, scope: str
) -> BankToken | str:
    """A bank token for `scope`, carrying the full delegation chain.

    Not cached: a payment token is spent once, and reusing one would hand a
    second payment an authorisation the customer granted to the first.
    """
    actor_token = None
    try:
        actor_token = await actor_chain.actor_token()
    except ActorChainError as exc:
        logger.warning("Proceeding without an act chain on the bank token: %s", exc)
    try:
        exchanged = await exchange_for_bank_token(
            token_endpoint=settings.outbound.oauth.token_endpoint,
            client_id=settings.outbound.oauth.client_id,
            client_secret=settings.outbound.oauth.client_secret.get_secret_value(),
            subject_token=get_access_token().token,  # type: ignore[union-attr]
            audience=settings.outbound.oauth.audience,
            scope=scope,
            actor_token=actor_token,
        )
    except BankTokenExchangeError as exc:
        logger.warning("Bank token exchange failed: %s", exc)
        return messages.BANK_ACCESS_FAILED
    return BankToken(
        access_token=exchanged.access_token, token_type="Bearer",
        expires_at=exchanged.expires_at, scope=exchanged.scope,
    )


async def _payment_token(*, settings: Settings, actor_chain: ActorChain, ctx: Context, requirement):
    return await _bank_token(
        settings=settings, actor_chain=actor_chain, ctx=ctx, scope=requirement.bank_scope
    )


async def _fundable_accounts(
    *, settings: Settings, actor_chain: ActorChain, ctx: Context, token_cache: BankTokenCache, key: str
) -> list[dict]:
    """The accounts the customer could pay from, for the approval card.

    Read with a token scoped to reading accounts, not to paying: the customer is
    choosing, and showing them the choice must not need the permission that
    spends it. Empty when they cannot be read; the caller decides what that
    means, and for the account a payment is taken from it means no payment.
    """
    from ai_banking_mcp_server.outbound.accounts import fetch_accounts

    token = await _bank_token(
        settings=settings, actor_chain=actor_chain, ctx=ctx,
        scope="apex:bank:accounts:read apex:bank:accounts:balances:read",
    )
    if isinstance(token, str):
        logger.info("Could not read the customer's accounts: %s", token)
        return []
    try:
        return await fetch_accounts(
            base_url=str(settings.outbound.api.base_url),
            verify_tls=settings.outbound.api.verify_tls,
            bank_token=token,
        )
    except BankApiError as exc:
        logger.info("Could not read the customer's accounts: %s", exc)
        return []


async def _saved_payee(*, settings: Settings, actor_chain: ActorChain, ctx: Context, name: str) -> dict:
    """The saved payee called `name`, for the consent record.

    Best effort, like the funding accounts: without it the consent still names
    the payee, it just cannot show their account number and bank.
    """
    from ai_banking_mcp_server.outbound.payees import fetch_payees

    token = await _bank_token(settings=settings, actor_chain=actor_chain, ctx=ctx, scope="apex:bank:payees:read")
    if isinstance(token, str):
        logger.info("Recording the payment consent without payee details: %s", token)
        return {}
    try:
        payees = await fetch_payees(
            base_url=str(settings.outbound.api.base_url),
            verify_tls=settings.outbound.api.verify_tls,
            bank_token=token,
        )
    except BankApiError as exc:
        logger.info("Recording the payment consent without payee details: %s", exc)
        return {}
    wanted = name.strip().casefold()
    return next((p for p in payees if str(p.get("name", "")).strip().casefold() == wanted), {})


# A currency marker the customer may have typed around the number: a symbol
# or an ISO code, on either side. Nothing else is stripped.
_CURRENCY_MARK = re.compile(r"^\s*(?:[$£€]|USD|EUR|GBP)?\s*(.*?)\s*(?:USD|EUR|GBP)?\s*$", re.IGNORECASE)
_PLAIN_AMOUNT = re.compile(r"^\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?$|^\d+(?:\.\d{1,2})?$")


def normalise_amount(amount: str) -> str | None:
    """`$1,250.5` -> `1250.50`; None when it is not unambiguously an amount.

    The model passes the amount as the customer said it, so "$100" arrived
    here and went on to the bank, which parses a number: NaN, and a 400 after
    the customer had already approved. Normalised once, on entry, so the
    consent, the approval prompt and the bank call all carry the same value.

    Strict on purpose. Money is never rounded (`10.005` is refused, not paid
    as 10.01), and anything else -- words, ranges, a negative -- is refused
    rather than guessed at.
    """
    match = _CURRENCY_MARK.match(amount or "")
    body = match.group(1) if match else ""
    if not _PLAIN_AMOUNT.match(body):
        return None
    try:
        value = Decimal(body.replace(",", ""))
    except InvalidOperation:
        return None
    if value <= 0:
        return None
    return f"{value:.2f}"


def register(
    mcp: MCPServer,
    *,
    settings: Settings,
    consent_client: ConsentClient,
    token_cache: BankTokenCache,
    locks: SessionLocks,
    actor_chain: ActorChain,
) -> None:
    step_up_client = StepUpClient(
        base_url=str(settings.stepup.base_url),
        application_id=settings.stepup.application_id,
        flow_secret=settings.stepup.flow_secret.get_secret_value(),
    )

    @mcp.tool(
        title="Make a payment",
        annotations=ToolAnnotations(
            read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True
        ),
    )
    async def make_payment(
        ctx: Context,
        payee: Annotated[str, Field(
            description=(
                'The `name` of a saved payee, exactly as returned by get_payees, for example "Dana Lee".'
            ),
        )],
        amount: Annotated[str, Field(
            description=(
                'The amount to pay as a plain positive number with at most two decimal places, for example '
                '"100" or "1250.50". A leading currency symbol or code and thousands separators are accepted '
                "and removed. The amount is never converted or rounded."
            ),
        )],
        reason: Annotated[str, Field(
            description=(
                "What the payment is for, in the customer's own words, for example \"Rent\" or \"Dinner last "
                "week\". It is shown on the approval the customer signs and written onto their statement as "
                "their own reference, so it has to come from them: pass it when they have said what the payment "
                "is for, and leave it empty when they have not. An empty reason is shown as no reference."
            ),
        )] = "",
        pay_from: Annotated[str, Field(
            description=(
                "The account the customer said to pay from, in their own words, for example \"savings\" or "
                "\"my checking account\". Leave it empty when they have not said. It only preselects that "
                "account on the approval card when exactly one of their accounts matches; the customer "
                "confirms it or picks another there."
            ),
        )] = "",
    ) -> Payment | InputRequiredResult:
        """Send money from the customer's account to one of their saved payees.

        Moves real money and cannot be undone. Each call is exactly one
        payment, so a repeated call is a second payment, not a retry.

        Before anything is paid, the customer is shown the payee, amount, reason
        and the account to pay from, and approves them by confirming with their
        passkey. The customer chooses the funding account during that approval;
        `pay_from` only preselects the one they named. Every payment needs its
        own approval; an earlier approval never covers another payment. The
        approval happens outside this conversation, and only the outcome is
        returned.

        On success, returns the payment: `paymentId` (the bank's reference),
        `status`, `payee`, `amount`, `reference`, `paidFrom` (the name of the
        account paid from), `balanceAfter` (that account's new balance),
        `currency` and `executedAt`. Otherwise returns an error stating whether
        a payment was made and what to do next.
        """
        if not payee or not amount:
            raise ToolError(
                "No payment was made: both payee and amount are required. Ask the customer for "
                "whichever is missing, then call make_payment again."
            )
        normalised = normalise_amount(amount)
        if normalised is None:
            raise ToolError(
                f"No payment was made: '{amount}' is not a valid amount. Pass a positive number with at "
                'most two decimal places, such as "100" or "1250.50". If you are unsure what the customer '
                "meant, ask them."
            )
        amount = normalised
        try:
            key = session_key(ctx)
            subject, actor, client_id, username, scopes = _identity()
        except SessionKeyError as exc:
            logger.warning("Refusing make_payment: %s", exc)
            raise ToolError(messages.NO_SESSION)

        requirement = CATALOG[MAKE_PAYMENT]
        if requirement.mcp_scope and requirement.mcp_scope not in scopes:
            logger.warning("Refusing make_payment: token lacks %s", requirement.mcp_scope)
            raise ToolError(messages.missing_scope(requirement.mcp_scope))
        if not username:
            # Without it the step-up cannot name whose authentication counts,
            # and guessing would be the whole vulnerability.
            logger.warning("Refusing make_payment: token carries no username claim")
            raise ToolError(
                "No payment was made: this sign-in cannot be used to confirm the customer's identity. "
                "Do not retry. Tell the customer to sign out, sign in again, and then ask for the payment again."
            )

        async def present(*, selected: str = "", notice: str = "") -> InputRequiredResult:
            """Start a step-up and show the payment card that carries its challenge."""
            saved_payee = await _saved_payee(settings=settings, actor_chain=actor_chain, ctx=ctx, name=payee)
            accounts = await _fundable_accounts(
                settings=settings, actor_chain=actor_chain, ctx=ctx, token_cache=token_cache, key=key
            )
            if not accounts:
                # The customer has to choose where the money comes from; with no
                # accounts to choose from there is nothing they could approve.
                raise ToolError(PAYMENT_SERVICE_DOWN)
            try:
                round_ = await step_up_client.begin(username)
            except NoPasskeyError:
                raise ToolError(PASSKEY_REQUIRED) from None
            except StepUpError as exc:
                logger.warning("Could not start the payment step-up: %s", exc)
                raise ToolError(
                    "No payment was made: identity confirmation could not be started because of a "
                    "temporary problem. Tell the customer, and call make_payment again only if they ask to retry."
                )
            if round_.mode != "passkey":
                # The card confirms with a passkey only, as the step-up flow
                # does (ADR 0012); a flow offering a password means the customer
                # has no passkey to offer.
                raise ToolError(PASSKEY_REQUIRED)
            logger.info("Requesting payment approval (payee=%s)", payee)
            return _authorization_form(
                payee=payee, amount=amount, reason=reason, accounts=accounts,
                passkey_challenge=round_.passkey_challenge or "", saved_payee=saved_payee,
                pay_from=pay_from, selected=selected, notice=notice,
                state={
                    "stage": "approve",
                    "exec": round_.state.execution_id, "chal": round_.state.challenge_token,
                    "issued": int(time.time()),
                    # What the card showed about the payee, so a change between
                    # showing and paying is refused rather than paid.
                    "payee": {
                        "accountNumber": str(saved_payee.get("accountNumber") or ""),
                        "bank": str(saved_payee.get("bank") or ""),
                        "currency": str(saved_payee.get("currency") or ""),
                    },
                },
            )

        stage = _stage(ctx)
        async with locks.for_session(key):
            # ---------------------------------------------------------- round 1
            if not stage:
                return await present()

            # ---------------------------------------------------------- round 2
            if stage.get("stage") != "approve":
                raise ToolError(PAYMENT_APPROVAL_STALE)
            answer = _answer(ctx, AUTHORIZATION_KEY)
            if answer is None:
                raise ToolError(
                    "No payment was made yet: the customer has not answered the payment approval. "
                    "Wait for them; do not call make_payment again in the meantime."
                )
            content = answer.get("content") or {}
            if answer.get("action") != "accept" or content.get("approve") is False:
                audit.info("DECLINED payment subject=%s payee=%s", subject, payee)
                raise ToolError(PAYMENT_DECLINED)

            account_id = str(content.get("accountId") or "")
            funding = await _fundable_accounts(
                settings=settings, actor_chain=actor_chain, ctx=ctx, token_cache=token_cache, key=key
            )
            if not funding:
                raise ToolError(PAYMENT_SERVICE_DOWN)
            if not any(str(a.get("id")) == account_id for a in funding):
                # The answer travels through the client; an account that is not
                # one of the customer's own is refused, never passed to the bank.
                audit.warning("REJECTED payment subject=%s: account %r is not theirs", subject, account_id)
                raise ToolError(
                    "No payment was made: the account chosen to pay from is not one of the customer's accounts. "
                    "Do not retry. Tell the customer the payment did not go through."
                )

            if time.time() - int(stage.get("issued") or 0) > CHALLENGE_WINDOW_SECONDS:
                # The challenge on this card has expired in ThunderID, so the
                # signature cannot be accepted whatever it says. Same payment,
                # fresh card, with the account they had picked kept.
                logger.info("Payment card expired before approval; issuing a fresh one (payee=%s)", payee)
                return await present(
                    selected=account_id,
                    notice="That confirmation timed out, so here is the payment again.",
                )

            signed = content.get(PASSKEY_RESPONSE_KEY)
            if not signed:
                raise ToolError(
                    "No payment was made: the confirmation from the customer's device did not arrive. "
                    "Tell them it did not go through, and call make_payment again only if they ask to retry."
                )
            try:
                inputs = json.loads(signed)
            except ValueError:
                raise ToolError(
                    "No payment was made: the confirmation from the customer's device could not be read. "
                    "Tell them it did not go through, and call make_payment again only if they ask to retry."
                )
            try:
                round_ = await step_up_client.submit(
                    StepUpState(execution_id=stage.get("exec", ""), challenge_token=stage.get("chal", "")), inputs
                )
            except StepUpError as exc:
                logger.warning("Payment step-up failed: %s", exc)
                raise ToolError(
                    "No payment was made: the customer's identity could not be confirmed (for example, a "
                    "cancelled device prompt). Tell them, and call make_payment again only if they ask to retry."
                )
            if round_.mode != "complete":
                logger.info("Payment step-up did not complete (mode=%s)", round_.mode)
                raise ToolError(
                    "No payment was made: the customer's device confirmation was not accepted. Tell them, "
                    "and call make_payment again only if they ask to retry."
                )

            assertion = round_.assertion or ""
            if assertion_subject(assertion) != subject:
                # Somebody authenticated, but not the customer this call is
                # for. Nothing about that is recoverable.
                audit.warning(
                    "REJECTED payment step-up: assertion subject=%s does not match token subject=%s",
                    assertion_subject(assertion), subject,
                )
                raise ToolError(
                    "No payment was made: the identity confirmed belongs to someone other than the signed-in "
                    "customer. Do not retry. Tell the customer the confirmation did not match their sign-in."
                )
            used = authenticators(assertion)
            step_up_label = ",".join(used) if used else "passkey"
            if "CredentialsAuthenticator" in used:
                # Only a passkey was asked for; a password here means the flow
                # is not the one this card was built for.
                raise ToolError(PASSKEY_REQUIRED)
            audit.info("STEP-UP OK subject=%s payee=%s amount=%s via=%s", subject, payee, amount, step_up_label)

            shown = stage.get("payee") or {}
            saved_payee = await _saved_payee(settings=settings, actor_chain=actor_chain, ctx=ctx, name=payee)
            current = {
                "accountNumber": str(saved_payee.get("accountNumber") or ""),
                "bank": str(saved_payee.get("bank") or ""),
                "currency": str(saved_payee.get("currency") or ""),
            }
            if current != shown:
                audit.warning("REJECTED payment subject=%s: payee %s changed after it was shown", subject, payee)
                raise ToolError(PAYEE_CHANGED)

            try:
                created = await consent_client.create_payment(
                    subject=subject, actor=actor, client_id=client_id,
                    payee=payee, amount=amount, reference=reason, step_up=step_up_label,
                    payee_account_number=shown.get("accountNumber", ""),
                    payee_bank=shown.get("bank", ""), currency=shown.get("currency", ""),
                    validity_seconds=settings.outbound.consent.payment_validity_seconds,
                )
                await consent_client.approve(
                    record=created, user_id=subject, account_id=account_id,
                    account=next((a for a in funding if str(a.get("id")) == account_id), None),
                )
            except ConsentServiceError as exc:
                logger.warning("Could not record the payment approval: %s", exc)
                raise ToolError(PAYMENT_SERVICE_DOWN)
            consent_id = created.consent_id
            audit.info(
                "APPROVED payment consent=%s subject=%s actor=%s account=%s payee=%s amount=%s via=%s",
                consent_id, subject, actor, account_id, payee, amount, step_up_label,
            )

            bank_token = await _payment_token(
                settings=settings, actor_chain=actor_chain, ctx=ctx, requirement=requirement
            )
            if isinstance(bank_token, str):
                # Approved but never spent: retire it now rather than leave an
                # approval looking live in the customer's consent portal.
                await consent_client.revoke(str(consent_id), user_id=subject)
                raise ToolError(
                    "No payment was made: the bank did not grant access to make it. Tell the customer to try "
                    "again shortly; do not retry in this turn."
                )

        try:
            result = await execute_payment(
                base_url=str(settings.outbound.api.base_url),
                verify_tls=settings.outbound.api.verify_tls,
                payee=payee, amount=amount, debtor_account=str(account_id),
                reference=reason, bank_token=bank_token,
            )
        except BankApiError as exc:
            logger.warning("Payment call failed: %s", exc)
            # Whatever happened, this approval is not to be used again.
            await consent_client.revoke(str(consent_id), user_id=subject)
            if exc.status == 409:
                raise ToolError(
                    "No new payment was made: this approval had already been used, so the payment may already "
                    "have gone through. Do not call make_payment again. Tell the customer it may already have "
                    "been paid and suggest they check their recent transactions before asking again."
                )
            if exc.status == 422:
                raise ToolError(
                    f"No payment was made: the chosen account does not have enough money for {amount}. "
                    "Tell the customer; if they want, call make_payment again so they can pick another "
                    "account or pay a smaller amount."
                )
            if exc.status in (400, 401, 403, 404):
                raise ToolError(
                    "No payment was made: the bank rejected the request. Do not retry with the same details. "
                    "Tell the customer the payment did not go through."
                )
            raise ToolError(
                "The bank did not confirm this payment, so whether it went through is unknown. Do not call "
                "make_payment again: a retry could pay twice. Tell the customer, and suggest checking their "
                "recent transactions before trying again."
            )
        audit.info("EXECUTED payment consent=%s payee=%s amount=%s account=%s",
                   consent_id, payee, amount, account_id)
        # The authorisation has now been spent. Retiring it is what stops a
        # used approval sitting ACTIVE in the customer's consent portal, where
        # it reads as a standing permission they never granted.
        await consent_client.revoke(str(consent_id), user_id=subject)
        # The account by its name, which is what the customer calls it; the
        # bank's record carries only its id.
        paid_from = next((a for a in funding if str(a.get("id")) == str(account_id)), {})
        return Payment(
            paymentId=result["paymentId"], status=result["status"], payee=result["payee"],
            amount=str(result["amount"]), reference=result.get("reference") or None,
            paidFrom=str(paid_from.get("name") or account_id), balanceAfter=result["balanceAfter"],
            currency=result["currency"], executedAt=result["executedAt"],
        )
