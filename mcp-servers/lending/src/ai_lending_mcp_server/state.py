"""Per-application locks, for this server instance.

A write tool reads the application, checks its status and writes, so two calls
for the same application must not interleave. The lock is in-process: the server
runs as a single replica.

The application id now comes from the model, so a caller can name ids that do not
exist. An entry therefore lives only while someone holds or waits for it, and is
removed when the last one leaves: made-up ids cannot grow the dictionary.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio


class ApplicationLocks:
    def __init__(self) -> None:
        #: application id -> [lock, number of holders and waiters]
        self._entries: dict[str, list] = {}

    @asynccontextmanager
    async def hold(self, application_id: str) -> AsyncIterator[None]:
        entry = self._entries.setdefault(application_id, [anyio.Lock(), 0])
        entry[1] += 1
        try:
            async with entry[0]:
                yield
        finally:
            entry[1] -= 1
            if entry[1] == 0 and self._entries.get(application_id) is entry:
                del self._entries[application_id]

    def is_held(self, application_id: str) -> bool:
        entry = self._entries.get(application_id)
        return entry is not None and entry[0].locked()

    def __len__(self) -> int:
        return len(self._entries)
