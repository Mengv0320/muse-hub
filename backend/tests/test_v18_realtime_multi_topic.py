"""Fifth round regression: one SSE stream must serve several topics."""

import asyncio
import json

import pytest

from app.core.exceptions import AppError
from app.routes.realtime_sessions import _parse_topics, agent_realtime_stream
from app.services import realtime_sessions_service as service
from app.services.muse_direct import realtime_sessions as gateway


def _event(name: str) -> dict:
    return {"seq": 1, "kind": name, "received_at": "2026-12-14T00:00:00Z", "data": {"name": name}}


def _frames(payloads: dict[str, list[dict]]):
    def poll(_agent, topic, _limit, _window):
        queue = payloads.get(topic) or []
        return [queue.pop(0)] if queue else []

    return poll


def _collect(topics, budget: int = 9) -> list[dict]:
    async def run() -> list[dict]:
        collected: list[dict] = []
        stream = service.stream_frames(object(), 4242, topics)
        async for frame in stream:
            if frame.startswith("data: "):
                collected.append(json.loads(frame[6:]))
            if len(collected) >= budget:
                break
        await stream.aclose()
        return collected

    return asyncio.run(run())


def test_parse_topics_keeps_order_and_dedupes():
    assert _parse_topics("tasks,activity,tasks") == ["tasks", "activity"]
    assert _parse_topics(" fs ") == ["fs"]


def test_disconnect_on_open_releases_quota():
    async def run():
        for _ in range(10):
            assert service.acquire_stream_slot(811)
            frames = service.stream_frames(object(), 811, ["activity"])
            assert '"open"' in await anext(frames)
            await frames.aclose()

    asyncio.run(run())


def test_disconnect_before_response_body(monkeypatch):
    monkeypatch.setattr(service, "get_agent", lambda *_: object())

    async def disconnected():
        return {"type": "http.disconnect"}

    async def blocked_send(_message):
        await asyncio.Event().wait()

    async def run():
        for _ in range(10):
            response = await agent_realtime_stream(812, "tasks", None)
            await response({"type": "http", "asgi": {"spec_version": "2.3"}}, disconnected, blocked_send)

    asyncio.run(run())


def test_failed_topic_does_not_end_other_topics(monkeypatch):
    def poll(_agent, topic, _limit, window):
        if topic == "activity":
            raise AppError("offline", 502)
        return [_event(topic)]

    monkeypatch.setattr(gateway, "poll_subscription_events", poll)
    monkeypatch.setattr(service, "MAX_STREAM_SECONDS", 0.2)
    frames = _collect(["activity", "fs"], 3)
    assert any(f["type"] == "event" and f["topic"] == "fs" for f in frames)


def test_parse_topics_rejects_empty_and_oversized():
    with pytest.raises(AppError):
        _parse_topics(" , ")
    with pytest.raises(AppError):
        _parse_topics("activity,tasks,fs,computer")


def test_stream_carries_all_subscribed_topics(monkeypatch):
    monkeypatch.setattr(service, "MAX_STREAM_SECONDS", 0.1)
    monkeypatch.setattr(
        gateway,
        "poll_subscription_events",
        _frames({"activity": [_event("a1")], "tasks": [_event("t1")], "fs": [_event("f1")]}),
    )
    frames = _collect(["activity", "tasks", "fs"])
    opened = frames[0]
    assert opened["type"] == "open"
    assert opened["topics"] == ["activity", "tasks", "fs"]

    events = [frame for frame in frames if frame["type"] == "event"]
    assert {frame["topic"] for frame in events} == {"activity", "tasks", "fs"}
    assert {frame["kind"] for frame in events} == {"a1", "t1", "f1"}


def test_stream_dedupes_duplicate_events(monkeypatch):
    monkeypatch.setattr(service, "MAX_STREAM_SECONDS", 0.7)
    monkeypatch.setattr(
        gateway,
        "poll_subscription_events",
        _frames({"tasks": [_event("dup"), _event("dup")]}),
    )
    frames = _collect(["tasks"], budget=4)
    events = [frame for frame in frames if frame["type"] == "event"]
    assert len(events) == 1
