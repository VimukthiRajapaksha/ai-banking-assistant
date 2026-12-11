"""An in-process cache of conversions, keyed by the file's content.

It saves the conversion only: the bytes are fetched every call. Sharing by
content across applications is safe because the paper's name comes from the
application record, not from the cache. Looked up and stored on the event
loop, never in the worker thread, so it needs no lock.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict

from ai_lending_mcp_server.documents.convert import CONVERTER_VERSION, Converted, UnreadablePaper


def cache_key(pdf_bytes: bytes, max_pages: int, max_chars: int) -> str:
    digest = hashlib.sha256(pdf_bytes).hexdigest()
    return f"{digest}:{CONVERTER_VERSION}:{max_pages}:{max_chars}"


class ConversionCache:
    """Holds a conversion, or the reason a file is unreadable, so a hostile file
    is not parsed again on every call. Oldest entry out when full."""

    def __init__(self, max_entries: int) -> None:
        self._max = max(1, max_entries)
        self._entries: OrderedDict[str, Converted | UnreadablePaper] = OrderedDict()

    def get(self, key: str) -> Converted | UnreadablePaper | None:
        entry = self._entries.get(key)
        if entry is not None:
            self._entries.move_to_end(key)
        return entry

    def put(self, key: str, value: Converted | UnreadablePaper) -> None:
        self._entries[key] = value
        self._entries.move_to_end(key)
        while len(self._entries) > self._max:
            self._entries.popitem(last=False)
