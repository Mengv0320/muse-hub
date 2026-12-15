"""Multi-domain Noise long-stream parsing, bounded backoff and a cancellable bridge.

The direct wrappers stay read-only: this module only opens subscription
streams (``*.subscribe``) and never issues a write RPC.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from typing import Any, AsyncIterator

from app.services.muse_direct.transport import _session

SUBSCRIBE_METHODS: dict[str, str] = {
    "activity": "activity.subscribe",
    "tasks": "tasks.subscribe",
    "computer": "computer.subscribe",
    "fs": "fs.subscribe",
    "artifacts": "artifacts.subscribe",
    "spaces": "spaces.subscribe",
    "identity": "identity.subscribe",
    "navigation": "navigation.subscribe",
    "theme": "theme.subscribe",
}
STREAM_DOMAINS: tuple[str, ...] = ("activity", "tasks", "computer")

DEFAULT_MAX_RECORDS = 200
DEFAULT_IDLE_SECONDS = 15.0
DEFAULT_OVERALL_SECONDS = 50.0
HEARTBEAT_SECONDS = 15.0
RECONNECT_AFTER_MS = 1500
BASE_BACKOFF_MS = 500
MAX_BACKOFF_MS = 10_000


def resolve_domain(domain: str, *, stream_only: bool = False) -> str:
    """Return the normalized stream domain or raise ValueError when unknown."""
    name = str(domain or "").strip().lower()
    allowed = STREAM_DOMAINS if stream_only else tuple(SUBSCRIBE_METHODS)
    if name not in allowed:
        raise ValueError(f"unsupported stream domain: {domain!r}")
    return name


def parse_record(record: bytes | str) -> dict[str, Any] | None:
    """Decode one raw Noise line; tolerate SSE ``data:`` prefixes and blanks."""
    if isinstance(record, (bytes, bytearray)):
        text = bytes(record).decode("utf-8", "replace")
    else:
        text = str(record)
    text = text.strip()
    if text.startswith("data:"):
        text = text[5:].strip()
    if not text or text.startswith(":"):
        return None
    try:
        payload = json.loads(text)
    except (TypeError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def classify_record(payload: dict[str, Any]) -> str:
    """Classify a decoded Noise record into event / heartbeat / error / closed."""
    kind = str(payload.get("type") or "").lower()
    if kind in {"heartbeat", "ping", "keepalive"}:
        return "heartbeat"
    if kind in {"error", "failed"}:
        return "error"
    if kind == "closed":
        return "closed"
    if payload.get("event") or kind == "event" or "payload" in payload:
        return "event"
    return "unknown"


def normalize_event(payload: dict[str, Any], domain: str) -> dict[str, Any]:
    """Shape one Muse event envelope into the Hub SSE event contract."""
    return {
        "type": "event",
        "domain": domain,
        "event": payload.get("event") or payload.get("kind") or "message",
        "seq": payload.get("seq"),
        "ts_ms": payload.get("ts_ms"),
        "payload": payload.get("payload", payload),
    }


def backoff_delay_ms(attempt: int) -> int:
    """Bounded exponential backoff: 500ms doubling, capped at 10s."""
    step = max(1, int(attempt))
    return min(BASE_BACKOFF_MS * (2 ** (step - 1)), MAX_BACKOFF_MS)


def _closed_event(domain: str, reason: str) -> dict[str, Any]:
    """Build the terminal SSE event that tells the client when to reconnect."""
    return {
        "type": "closed",
        "domain": domain,
        "reason": reason,
        "reconnect_after_ms": RECONNECT_AFTER_MS,
    }


class NoiseStreamBridge:
    """Bridge one blocking Noise subscription into an asyncio queue."""

    def __init__(
        self,
        agent: Any,
        domain: str,
        *,
        max_records: int = DEFAULT_MAX_RECORDS,
        idle_timeout: float = DEFAULT_IDLE_SECONDS,
        overall_timeout: float = DEFAULT_OVERALL_SECONDS,
    ) -> None:
        self.domain = resolve_domain(domain, stream_only=True)
        self.method = SUBSCRIBE_METHODS[self.domain]
        self._agent = agent
        self._max_records = max_records
        self._idle_timeout = idle_timeout
        self._overall_timeout = overall_timeout
        self._queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._gateway: Any = None
        self._closed = threading.Event()

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Start the daemon reader thread bound to the given event loop."""
        self._loop = loop
        self._thread = threading.Thread(target=self._run, name="muse-noise-stream", daemon=True)
        self._thread.start()

    def _push(self, event: dict[str, Any]) -> None:
        """Schedule one queue write on the owning loop from any thread."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            loop.call_soon_threadsafe(self._queue.put_nowait, event)
        except RuntimeError:
            return

    def _on_record(self, record: bytes) -> None:
        """Convert one raw record line into a queue event."""
        payload = parse_record(record)
        if payload is None:
            return
        kind = classify_record(payload)
        if kind == "event":
            self._push(normalize_event(payload, self.domain))
        elif kind == "heartbeat":
            self._push({"type": "heartbeat", "domain": self.domain})
        elif kind == "error":
            self._push({"type": "error", "domain": self.domain, "message": str(payload)[:300]})
        else:
            self._push({"type": "unknown", "domain": self.domain})

    def _run(self) -> None:
        """Own the blocking subscription for the lifetime of the bridge."""
        try:
            with _session(self._agent, slot="noise-stream", use_pool=False) as gateway:
                self._gateway = gateway
                if self._closed.is_set():
                    return
                gateway.subscribe_raw(
                    self.method,
                    body={},
                    max_records=self._max_records,
                    idle_timeout=self._idle_timeout,
                    overall_timeout=self._overall_timeout,
                    on_record=self._on_record,
                )
        except Exception as exc:  # noqa: BLE001 - surfaced as an SSE error event
            self._push({
                "type": "error",
                "domain": self.domain,
                "error_type": type(exc).__name__,
                "message": (str(exc) or type(exc).__name__)[:300],
            })
        finally:
            self._push({"type": "closed", "domain": self.domain, "reason": "upstream_closed"})

    async def next_event(self, timeout: float) -> dict[str, Any] | None:
        """Wait for one event, returning None after the timeout."""
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=max(0.05, timeout))
        except (asyncio.TimeoutError, TimeoutError):
            return None

    def close(self) -> None:
        """Stop the bridge and close the underlying Noise websocket immediately."""
        self._closed.set()
        gateway = self._gateway
        if gateway is None:
            return
        try:
            gateway.close()
        except Exception:  # noqa: BLE001 - best-effort close on cancellation
            pass


async def stream_events(
    agent: Any,
    domain: str,
    *,
    max_seconds: float = DEFAULT_OVERALL_SECONDS,
    heartbeat: float = HEARTBEAT_SECONDS,
) -> AsyncIterator[dict[str, Any]]:
    """Yield SSE-ready dicts for one domain; always closes the bridge on exit."""
    resolved = resolve_domain(domain, stream_only=True)
    seconds = max(1.0, float(max_seconds))
    bridge = NoiseStreamBridge(agent, resolved, overall_timeout=seconds)
    bridge.start(asyncio.get_running_loop())
    deadline = time.monotonic() + seconds
    try:
        yield {"type": "open", "domain": resolved, "method": SUBSCRIBE_METHODS[resolved]}
        while time.monotonic() < deadline:
            remaining = deadline - time.monotonic()
            event = await bridge.next_event(min(heartbeat, max(remaining, 0.05)))
            if event is None:
                yield {"type": "heartbeat", "domain": resolved}
                continue
            if event.get("type") == "closed":
                yield _closed_event(resolved, str(event.get("reason") or "upstream_closed"))
                return
            yield event
            if event.get("type") == "error":
                return
        yield _closed_event(resolved, "server_timeout")
    finally:
        bridge.close()
