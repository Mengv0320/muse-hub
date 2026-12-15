"""Shared process-local state for direct Meta Muse transport."""

import threading
from typing import Any


PROXY_LOCK = threading.RLock()

_POOL_LOCK = threading.Lock()

_GW_POOL: dict[tuple, tuple[threading.Lock, Any, float]] = {}

_CANCEL_LOCK = threading.Lock()

_CANCEL_EVENTS: dict[int, threading.Event] = {}


__all__ = [
    "PROXY_LOCK",
    "_POOL_LOCK",
    "_GW_POOL",
    "_CANCEL_LOCK",
    "_CANCEL_EVENTS",
]
