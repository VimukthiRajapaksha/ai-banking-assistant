"""The get_payees tool: the customer's saved beneficiaries.

Read-only and consent-free. A payee list is who the customer has already
chosen to pay; it carries no balance and no history, and requiring approval to
resolve "pay Dana" would put a consent form in front of a payment that already
carries its own authorisation. The token's scope is the whole authorisation.
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import InputRequiredResult, ToolAnnotations

from ai_banking_mcp_server.outbound.client import BankApiError
from ai_banking_mcp_server.outbound.actor_chain import ActorChain
from ai_banking_mcp_server.outbound.consent import ConsentClient
from ai_banking_mcp_server.outbound.payees import fetch_payees
from ai_banking_mcp_server.settings import Settings
from ai_banking_mcp_server.state import BankTokenCache, SessionLocks
from ai_banking_mcp_server.tools import consent_gate, messages
from ai_banking_mcp_server.tools.catalog import GET_PAYEES
from ai_banking_mcp_server.tools.results import Payee, Payees

logger = logging.getLogger(__name__)


def register(
    mcp: MCPServer,
    *,
    settings: Settings,
    consent_client: ConsentClient,
    token_cache: BankTokenCache,
    locks: SessionLocks,
    actor_chain: ActorChain,
) -> None:
    @mcp.tool(
        title="Get saved payees",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True),
    )
    async def get_payees(ctx: Context) -> Payees | InputRequiredResult:
        """List the customer's saved payees: the people and organisations they can pay.

        Use it to find who the customer means by a name or a description such
        as "my landlord" or "the electricity bill", and to answer questions
        about who they pay. It is the only source of valid payee names. It
        returns no balances and no payment history; for past payments, use
        get_transactions.

        Returns `payees`, most recently paid first: `name` (the name to use
        when paying them), `type` (for example friend, utility or landlord),
        `bank`, `currency` and `lastPaidOn` (YYYY-MM-DD).

        Read-only, safe to repeat, and needs no approval from the customer.
        """
        gate = await consent_gate.clear(
            ctx, GET_PAYEES, settings=settings, consent_client=consent_client,
            token_cache=token_cache, locks=locks, actor_chain=actor_chain,
        )
        if isinstance(gate, InputRequiredResult):
            return gate

        try:
            payees = await fetch_payees(
                base_url=str(settings.outbound.api.base_url),
                verify_tls=settings.outbound.api.verify_tls, bank_token=gate.bank_token
            )
        except BankApiError as exc:
            logger.warning("Payees call failed: %s", exc)
            token_cache.invalidate(gate.session_key)
            raise ToolError(messages.bank_api_failure("payees", exc)) from exc
        logger.info("Fetched %d payee(s)", len(payees))
        # No `id` and no `accountNumber`: no tool takes either, and a payee's
        # account number is a third party's detail the model never needs.
        return Payees(payees=[
            Payee(name=p["name"], type=p["type"], bank=p["bank"], currency=p["currency"], lastPaidOn=p["lastPaidOn"])
            for p in payees
        ])
