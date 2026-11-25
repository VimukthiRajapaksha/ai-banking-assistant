"""The get_products tool: the bank's catalogue of loans, mortgages and savings.

Public information, so no consent and no bank token: nothing in the catalogue
belongs to a customer, and asking permission to show it would suggest it did.
The caller still needs a valid MCP token, like any other call.
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from ai_banking_mcp_server.outbound.client import BankApiError
from ai_banking_mcp_server.outbound.products import fetch_products
from ai_banking_mcp_server.settings import Settings
from ai_banking_mcp_server.tools import messages
from ai_banking_mcp_server.tools.results import Product, Products, TermMonths

logger = logging.getLogger(__name__)


def register(mcp: MCPServer, *, settings: Settings, **_: object) -> None:
    @mcp.tool(
        title="Get bank products",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True),
    )
    async def get_products() -> Products:
        """List the loans, mortgages and savings accounts the bank offers, with their rates and limits.

        Use it for questions about what the bank offers: interest rates,
        borrowing limits, terms, or which product suits a need. It describes
        products anyone could apply for, not the customer's own accounts; for
        those, use get_accounts. It cannot check eligibility or start an
        application.

        Returns `products`, each with `name`, `type` (LOAN, MORTGAGE or
        SAVINGS), `description`, `interestRate` (annual, in percent: 5.9 means
        5.9% a year), `rateType` (FIXED or VARIABLE), `minAmount` and
        `maxAmount` (null when there is no limit), `termMonths` (`min` and
        `max`, or null when the product has no term) and `currency`.

        Read-only, safe to repeat, and needs no approval from the customer.
        """
        try:
            products = await fetch_products(
                base_url=str(settings.outbound.api.base_url),
                verify_tls=settings.outbound.api.verify_tls,
            )
        except BankApiError as exc:
            logger.warning("Products call failed: %s", exc)
            raise ToolError(messages.bank_api_failure("products", exc)) from exc
        logger.info("Fetched %d product(s)", len(products))
        # No `id`: no tool takes one.
        return Products(products=[
            Product(
                name=p["name"], type=p["type"], description=p["description"],
                interestRate=p["interestRate"], rateType=p["rateType"],
                minAmount=p.get("minAmount"), maxAmount=p.get("maxAmount"),
                termMonths=TermMonths(**p["termMonths"]) if p.get("termMonths") else None,
                currency=p["currency"],
            )
            for p in products
        ])
