"""The get_accounts tool: consent-gated read of the user's accounts."""

from __future__ import annotations

import logging

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import InputRequiredResult, ToolAnnotations

from ai_banking_mcp_server.outbound.accounts import fetch_accounts
from ai_banking_mcp_server.outbound.actor_chain import ActorChain
from ai_banking_mcp_server.outbound.client import BankApiError
from ai_banking_mcp_server.outbound.consent import ConsentClient
from ai_banking_mcp_server.settings import Settings
from ai_banking_mcp_server.state import (
    BankTokenCache,
    SessionLocks,
)
from ai_banking_mcp_server.tools import consent_gate, messages
from ai_banking_mcp_server.tools.catalog import GET_ACCOUNTS
from ai_banking_mcp_server.tools.results import Account, Accounts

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
        title="Get bank accounts",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True),
    )
    async def get_accounts(ctx: Context) -> Accounts | InputRequiredResult:
        """List the bank accounts the signed-in customer holds, with each one's current balance.

        Use it for questions about the customer's own accounts and balances,
        and to find an account's `id`, which get_transactions takes as
        `account_id`; it is the only source of account ids. It returns no
        transactions and no payees. For accounts and rates the bank offers,
        rather than ones the customer holds, use get_products.

        Returns `accounts`, one entry per account: `id`, `accountNumber` (the
        number the customer knows the account by), `name`, `type` (for example
        CURRENT or SAVINGS), `currency` (an ISO 4217 code) and `balance`.

        Read-only and safe to repeat. The customer may first be asked to
        approve account access; that happens outside this conversation, and
        later calls in the session reuse the approval.
        """
        gate = await consent_gate.clear(
            ctx, GET_ACCOUNTS, settings=settings, consent_client=consent_client,
            token_cache=token_cache, locks=locks, actor_chain=actor_chain,
        )
        if isinstance(gate, InputRequiredResult):
            return gate

        try:
            accounts = await fetch_accounts(
                base_url=str(settings.outbound.api.base_url),
                verify_tls=settings.outbound.api.verify_tls, bank_token=gate.bank_token
            )
        except BankApiError as exc:
            logger.warning("Accounts call failed: %s", exc)
            token_cache.invalidate(gate.session_key)
            raise ToolError(messages.bank_api_failure("accounts", exc)) from exc
        logger.info("Fetched %d account(s)", len(accounts))
        return Accounts(accounts=[
            Account(
                id=a["id"], accountNumber=a["accountNumber"], name=a["name"],
                type=a["type"], currency=a["currency"], balance=a["balance"],
            )
            for a in accounts
        ])
