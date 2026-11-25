"""The get_transactions tool: consent-gated read of transaction history.

Rides the same account-information consent as get_accounts -- transactions are
a permission within it, not a separate consent -- so a user who has already
approved account access is not asked again.
"""

from __future__ import annotations

import logging
from typing import Annotated

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import InputRequiredResult, ToolAnnotations
from pydantic import Field

from ai_banking_mcp_server.outbound.client import BankApiError
from ai_banking_mcp_server.outbound.actor_chain import ActorChain
from ai_banking_mcp_server.outbound.consent import ConsentClient
from ai_banking_mcp_server.outbound.transactions import fetch_transactions
from ai_banking_mcp_server.settings import Settings
from ai_banking_mcp_server.state import (
    BankTokenCache,
    SessionLocks,
)
from ai_banking_mcp_server.tools import consent_gate, messages
from ai_banking_mcp_server.tools.catalog import GET_TRANSACTIONS
from ai_banking_mcp_server.tools.results import Transaction, Transactions

logger = logging.getLogger(__name__)

MAX_LIMIT = 100
DEFAULT_LIMIT = 10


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
        title="Get account transactions",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True),
    )
    async def get_transactions(
        ctx: Context,
        account_id: Annotated[str | None, Field(
            description=(
                'The `id` of one account, exactly as returned by get_accounts, for example "acc-sav-8842". '
                "An account's name or type is not accepted. Omit it to read every account's "
                "transactions together."
            ),
        )] = None,
        limit: Annotated[int, Field(
            ge=1, le=MAX_LIMIT,
            description=f"How many transactions to return, from 1 to {MAX_LIMIT}. Defaults to {DEFAULT_LIMIT}.",
        )] = DEFAULT_LIMIT,
        offset: Annotated[int, Field(
            ge=0,
            description="How many of the newest transactions to skip, for the next page. Defaults to 0.",
        )] = 0,
    ) -> Transactions | InputRequiredResult:
        """List the customer's transactions, newest first, for one account or for all of them.

        Use it for questions about spending, income, payments made or
        received, and recent activity. Pass `account_id` to read one account;
        omit it to read every account at once, which takes one call where one
        call per account would take several. There is no filtering by date,
        merchant, category or amount: page through the results with `limit`
        and `offset` and filter them yourself.

        Returns `transactions`, newest first, each with `date` (YYYY-MM-DD),
        `account` (the account's name), `description` (the merchant or
        counterparty), `category`, `amount` (negative for money out, positive
        for money in) and `currency`; `total`, the number of transactions
        that match in all; and `nextOffset`, the `offset` for the next page,
        or null when there are no more.

        Read-only and safe to repeat. Transaction history is a separate
        permission from balances, so the customer may first be asked to
        approve access; that happens outside this conversation.
        """
        gate = await consent_gate.clear(
            ctx, GET_TRANSACTIONS, settings=settings, consent_client=consent_client,
            token_cache=token_cache, locks=locks, actor_chain=actor_chain,
        )
        if isinstance(gate, InputRequiredResult):
            return gate

        try:
            page = await fetch_transactions(
                base_url=str(settings.outbound.api.base_url),
                verify_tls=settings.outbound.api.verify_tls,
                # An empty string is the model omitting it the other way.
                account_id=account_id or None,
                limit=limit,
                offset=offset,
                bank_token=gate.bank_token,
            )
        except BankApiError as exc:
            logger.warning("Transactions call failed: %s", exc)
            token_cache.invalidate(gate.session_key)
            raise ToolError(
                messages.bank_api_failure("transactions", exc, by_account_id=bool(account_id))
            ) from exc
        logger.info("Fetched %d of %d transaction(s)", len(page.items), page.total)
        end = offset + len(page.items)
        # Not the bank's row: its `id`, `accountId` and `accountNumber` are
        # repeated on every transaction and no tool takes them.
        return Transactions(
            transactions=[
                Transaction(
                    date=t["date"], account=t["accountName"], description=t["description"],
                    category=t["category"], amount=t["amount"], currency=t["currency"],
                )
                for t in page.items
            ],
            total=page.total,
            nextOffset=end if end < page.total else None,
        )
