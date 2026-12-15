"""Cooperative cancellation state for direct Meta Muse runs."""

import threading

from app.services.muse_direct.state import _CANCEL_EVENTS, _CANCEL_LOCK


def interrupt_agent(agent_id: int) -> None:
    """Signal any in-flight _await_rich loop for this agent to abort immediately."""
    with _CANCEL_LOCK:
        evt = _CANCEL_EVENTS.get(agent_id)
        if evt is not None:
            evt.set()

def _begin_cancel_event(agent_id: int | None) -> threading.Event | None:
    if agent_id is None:
        return None
    evt = threading.Event()
    with _CANCEL_LOCK:
        _CANCEL_EVENTS[agent_id] = evt
    return evt

def _clear_cancel_event(agent_id: int | None, evt: threading.Event | None) -> None:
    if agent_id is None or evt is None:
        return
    with _CANCEL_LOCK:
        if _CANCEL_EVENTS.get(agent_id) is evt:
            _CANCEL_EVENTS.pop(agent_id, None)

def _active_cancel_event(agent_id: int | None) -> threading.Event | None:
    if agent_id is None:
        return None
    with _CANCEL_LOCK:
        return _CANCEL_EVENTS.get(agent_id)


__all__ = [
    "interrupt_agent",
    "_begin_cancel_event",
    "_clear_cancel_event",
    "_active_cancel_event",
]
