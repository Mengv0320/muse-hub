"""Regression tests for delta isolation and chat.subscribe subscription lifetime."""
import json
import queue
import threading
import time
from types import SimpleNamespace

import pytest

from app.services.muse_direct import chat as chat_mod


def _delta(name: str, message_id: str, text: str = "", transcript: str | None = None):
    payload = {"message_id": message_id, "session_id": "s1"}
    if text:
        payload["text"] = text
    if transcript is not None:
        payload["transcript"] = {"text": transcript}
    return json.dumps({"event": name, "payload": payload})


def _inbox(*records: str):
    box = SimpleNamespace(events=queue.Queue())
    for record in records:
        box.events.put(record)
    return box


def _new_state():
    return chat_mod._new_delta_state({"session_id": "s1"})


def _drain(state, *records: str) -> list[str]:
    seen: list[str] = []
    chat_mod._drain_deltas(_inbox(*records), state, seen.append, [0.0])
    return seen


def test_consecutive_messages_do_not_concatenate():
    state = _new_state()
    seen = _drain(state, _delta("delta.message_start", "ma"), _delta("delta.text_append", "ma", "A"))
    assert seen[-1] == "✍️ A"
    state["emit_at"] = 0.0
    seen = _drain(state, _delta("delta.message_start", "mb"), _delta("delta.text_append", "mb", "B"))
    assert seen[-1] == "✍️ B"
    assert "A" not in seen[-1]


def test_interleaved_events_only_show_active_message():
    state = _new_state()
    seen = _drain(
        state,
        _delta("delta.message_start", "ma"),
        _delta("delta.message_start", "mb"),
        _delta("delta.text_append", "ma", "alpha"),
        _delta("delta.text_append", "mb", "beta"),
    )
    assert seen == ["✍️ beta"]


def test_same_message_increments_accumulate():
    state = _new_state()
    _drain(state, _delta("delta.message_start", "ma"), _delta("delta.text_append", "ma", "he"))
    state["emit_at"] = 0.0
    seen = _drain(state, _delta("delta.text_append", "ma", "llo"))
    assert seen[-1] == "✍️ hello"
    assert state["text"] == "hello"


def test_message_done_falls_back_to_transcript():
    state = _new_state()
    seen = _drain(state, _delta("delta.message_start", "ma"),
                  _delta("delta.message_done", "ma", transcript="final answer"))
    assert seen[-1] == "✍️ final answer"


class _BlockingGateway:
    def __init__(self):
        self.closed = False
        self.entered = threading.Event()

    def subscribe_raw(self, *_args, **_kwargs):
        self.entered.set()
        while not self.closed:
            time.sleep(0.01)

    def close(self):
        self.closed = True


def test_close_releases_reader_thread(monkeypatch):
    gateway = _BlockingGateway()

    class _Session:
        def __enter__(self):
            return gateway

        def __exit__(self, *_exc):
            gateway.close()
            return False

    monkeypatch.setattr(chat_mod, "_session", lambda *_a, **_k: _Session())
    inbox = chat_mod._DeltaInbox(SimpleNamespace(id=1), 5.0, None).start()
    assert inbox.ready.wait(2.0) and gateway.entered.wait(2.0)
    started = time.time()
    inbox.close()
    assert gateway.closed and inbox.closed
    assert time.time() - started < 3.0
    assert not inbox._thread.is_alive()


class _FakeInbox:
    closes = 0

    def __init__(self, *_args, **_kwargs):
        self.ready = threading.Event()
        self.ready.set()

    def start(self):
        return self

    def close(self, timeout: float = 2.0):
        type(self).closes += 1


class _PollGateway:
    def call_json(self, *_args, **_kwargs):
        return {"chat_events": []}

    def _open(self, *_args, **_kwargs):
        return {}


@pytest.mark.parametrize("error", [
    chat_mod.MuseCancelledError("已手动停止生成"),
    chat_mod.MuseDirectError("等待 Meta Muse 回复超时"),
    RuntimeError("socket exploded"),
])
def test_send_rich_once_always_releases_inbox(monkeypatch, error):
    _FakeInbox.closes = 0
    monkeypatch.setattr(chat_mod, "_DeltaInbox", _FakeInbox)

    class _Session:
        def __enter__(self):
            return _PollGateway()

        def __exit__(self, *_exc):
            return False

    monkeypatch.setattr(chat_mod, "_session", lambda *_a, **_k: _Session())

    def _raise(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(chat_mod, "_await_rich", _raise)
    with pytest.raises(type(error)):
        chat_mod._send_rich_once(SimpleNamespace(id=1), {}, {}, 5.0, True)
    assert _FakeInbox.closes == 1
