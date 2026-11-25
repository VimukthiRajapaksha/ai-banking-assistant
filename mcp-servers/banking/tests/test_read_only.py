"""Read-only mode leaves out every tool that changes anything."""

from ai_banking_mcp_server.server import REGISTRATIONS, tools_to_register
from ai_banking_mcp_server.tools.catalog import CATALOG, MAKE_PAYMENT


def test_every_tool_is_offered_by_default():
    assert tools_to_register(read_only=False) == list(REGISTRATIONS.values())


def test_read_only_leaves_out_the_tools_that_write():
    offered = tools_to_register(read_only=True)
    assert REGISTRATIONS[MAKE_PAYMENT] not in offered
    assert offered == [r for t, r in REGISTRATIONS.items() if not CATALOG[t].writes]


def test_only_the_payment_tool_writes():
    assert {t for t in REGISTRATIONS if CATALOG[t].writes} == {MAKE_PAYMENT}
