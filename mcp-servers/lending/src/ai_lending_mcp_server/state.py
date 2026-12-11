"""Per-application locks, for this server instance.

A write tool reads the application, checks its status and writes, so two calls
for the same application must not interleave. The lock is in-process: the
server runs as a single replica.
"""

from __future__ import annotations

import time

import anyio

_IDLE_TTL_SECONDS = 3600.0


class ApplicationLocks:
    """One lock per application id, evicted once idle so the dictionary does not
    grow for the life of the process. A held lock is never evicted."""

    def __init__(self) -> None:
        self._locks: dict[str, anyio.Lock] = {}
        self._last_used: dict[str, float] = {}

    def _sweep(self) -> None:
        cutoff = time.monotonic() - _IDLE_TTL_SECONDS
        for key in [k for k, seen in self._last_used.items() if seen < cutoff]:
            lock = self._locks.get(key)
            if lock is not None:
                try:
                    if lock.locked():
                        continue
                except RuntimeError:
                    continue
            self._locks.pop(key, None)
            self._last_used.pop(key, None)

    def for_application(self, application_id: str) -> anyio.Lock:
        self._sweep()
        self._last_used[application_id] = time.monotonic()
        return self._locks.setdefault(application_id, anyio.Lock())
