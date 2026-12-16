"""Tests for side-chat pruning, official activity timeline, sub-agents and goals."""

import contextlib
import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.exceptions import register_exception_handlers
from app.models import ChannelMember
from app.routes import native_ops
from app.services.muse_direct import session_activity
from app.services.muse_direct.errors import MuseDirectError


@pytest.fixture()
def nc_client(client):
    """Mount only the native-ops router on a local app until main.py wires it."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(native_ops.router)
    with TestClient(app) as local:
        yield local


class _FakeGateway:
    def __init__(self, unsupported: tuple[str, ...] = ()):
        self.calls: list[tuple[str, dict]] = []
        self.unsupported = set(unsupported)

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        self.calls.append((method, {"path_params": path_params, "body": body, "query": query}))
        if method in self.unsupported:
            raise MuseDirectError("unsupported route")
        if method == "activity.list":
            return {"activity": [
                {"event_id": "evt-1", "name": "已创建目标", "summary": "目标：每日简报",
                 "status": "done", "created_at": "2026-12-13T10:00:00Z", "goal_id": "goal-1"},
                {"id": "evt-2", "title": "子 Agent 完成", "detail": "写完了",
                 "status": "ok", "timestamp": 1765600000},
                {"id": ""},
            ]}
        if method == "subagents.list":
            return {"subagents": [
                {"id": "sub-1", "name": "Researcher", "status": "working", "role": "research"},
            ]}
        if method == "subagents.status":
            return {"sub-1": "working"}
        if method == "goals.list":
            return {"goals": [
                {"goal_id": "goal-1", "name": "每日简报", "summary": "每天 9 点",
                 "status": "active", "schedule_key": "daily@09:00", "updated_at_ms": 1765600000000},
            ]}
        return {"ok": True}


@pytest.fixture()
def nc_agent(agent_factory):
    """Create one logged-in direct Muse agent for gateway-free route tests."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")


def _patch_session(monkeypatch, gateway):
    @contextlib.contextmanager
    def _fake_session(_agent, **_kwargs):
        yield gateway

    monkeypatch.setattr(session_activity, "_session", _fake_session)
    return gateway


def _fake_agent():
    return SimpleNamespace(id=1, handle="muse", muse_cookie_enc="enc", muse_proxy_url=None)


def test_v15_archive_route_passes_query_action(nc_client, admin_headers, nc_agent, monkeypatch):
    calls: list[tuple] = []

    def fake_op(agent, kind, session_id):
        calls.append((agent.id, kind, session_id))
        return {"ok": True}

    monkeypatch.setattr(session_activity, "session_op", fake_op)
    res = nc_client.post(
        f"/api/agents/{nc_agent['id']}/meta-sessions/sess-abc/archive",
        params={"action": "unarchive"},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert res.json()["data"]["action"] == "unarchive"
    assert calls == [(nc_agent["id"], "unarchive", "sess-abc")]


def test_v15_archive_route_accepts_body_action_and_default(nc_client, admin_headers, nc_agent, monkeypatch):
    calls: list[tuple] = []
    monkeypatch.setattr(
        session_activity, "session_op",
        lambda agent, kind, session_id: calls.append((kind, session_id)) or {"ok": True},
    )
    res = nc_client.post(
        f"/api/agents/{nc_agent['id']}/meta-sessions/sess-xyz/archive",
        json={"action": "delete"},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert calls[-1] == ("delete", "sess-xyz")

    res = nc_client.post(
        f"/api/agents/{nc_agent['id']}/meta-sessions/sess-xyz/archive",
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert calls[-1] == ("archive", "sess-xyz")


def test_v15_rename_route_trims_title(nc_client, admin_headers, nc_agent, monkeypatch):
    calls: list[tuple] = []

    def fake_rename(agent, session_id, title):
        calls.append((agent.id, session_id, title))
        return {"ok": True}

    monkeypatch.setattr(session_activity, "rename_session", fake_rename)
    res = nc_client.patch(
        f"/api/agents/{nc_agent['id']}/meta-sessions/sess-1",
        json={"title": "  新旁聊标题  "},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert res.json()["data"]["title"] == "新旁聊标题"
    assert calls == [(nc_agent["id"], "sess-1", "  新旁聊标题  ")]


def test_v15_delete_turn_passes_message_and_session(nc_client, admin_headers, nc_agent, monkeypatch):
    calls: list[tuple] = []

    def fake_delete(agent, message_id, session_id=None):
        calls.append((agent.id, message_id, session_id))
        return {"ok": True}

    monkeypatch.setattr(session_activity, "delete_chat_turn", fake_delete)
    res = nc_client.post(
        f"/api/agents/{nc_agent['id']}/meta-sessions/delete-turn",
        json={"message_id": "msg-1", "session_id": "sess-9"},
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert res.json()["data"]["message_id"] == "msg-1"
    assert calls == [(nc_agent["id"], "msg-1", "sess-9")]


def test_v15_archive_rejects_traversal_session_id(nc_client, admin_headers, nc_agent):
    res = nc_client.post(
        f"/api/agents/{nc_agent['id']}/meta-sessions/bad..id/archive",
        headers=admin_headers,
    )
    assert res.status_code == 400, res.text
    assert "session_id" in res.json()["detail"]


def test_v15_reset_side_chat_archives_and_clears_member(
    client, nc_client, admin_headers, nc_agent, monkeypatch
):
    slug = f"nc-{uuid.uuid4().hex[:8]}"
    created = client.post(
        "/api/channels",
        json={"slug": slug, "name": "Native Ops"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    channel_id = created.json()["data"]["id"]
    added = client.post(
        f"/api/channels/{channel_id}/members",
        json={"agent_id": nc_agent["id"]},
        headers=admin_headers,
    )
    assert added.status_code == 201, added.text

    from app.core.db import SessionLocal

    with SessionLocal() as db:
        member = db.scalar(select(ChannelMember).where(
            ChannelMember.channel_id == channel_id,
            ChannelMember.agent_id == nc_agent["id"],
        ))
        member.meta_session_id = "old-session-1"
        db.commit()

    calls: list[tuple] = []
    monkeypatch.setattr(
        session_activity, "session_op",
        lambda agent, kind, session_id: calls.append((agent.id, kind, session_id)) or {"ok": True},
    )
    res = nc_client.post(
        f"/api/channels/{channel_id}/agents/{nc_agent['id']}/reset-side-chat",
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert res.json()["data"]["archived_session_id"] == "old-session-1"
    assert calls == [(nc_agent["id"], "archive", "old-session-1")]

    with SessionLocal() as db:
        member = db.scalar(select(ChannelMember).where(
            ChannelMember.channel_id == channel_id,
            ChannelMember.agent_id == nc_agent["id"],
        ))
        assert member.meta_session_id is None


def test_v15_reset_side_chat_requires_membership(nc_client, admin_headers, nc_agent):
    res = nc_client.post(
        f"/api/channels/999999/agents/{nc_agent['id']}/reset-side-chat",
        headers=admin_headers,
    )
    assert res.status_code == 404, res.text



def test_v15_list_activity_normalizes_rows(monkeypatch):
    gateway = _patch_session(monkeypatch, _FakeGateway())
    items = session_activity.list_activity(_fake_agent(), limit=5)
    assert items == [
        {
            "id": "evt-1", "title": "已创建目标", "summary": "目标：每日简报",
            "status": "done", "timestamp": "2026-12-13T10:00:00Z", "goal_id": "goal-1",
        },
        {
            "id": "evt-2", "title": "子 Agent 完成", "summary": "写完了",
            "status": "ok", "timestamp": 1765600000, "goal_id": None,
        },
    ]
    assert gateway.calls[0][0] == "activity.list"


def test_v15_list_subagents_degrades_when_route_unsupported(monkeypatch):
    _patch_session(monkeypatch, _FakeGateway(unsupported=("subagents.list",)))
    degraded = session_activity.list_subagents(_fake_agent())
    assert degraded == {"items": [], "status": {}}

    _patch_session(monkeypatch, _FakeGateway(unsupported=("subagents.status",)))
    partial = session_activity.list_subagents(_fake_agent())
    assert partial["items"][0]["name"] == "Researcher"
    assert partial["status"] == {}


def test_v15_list_subagents_normalizes_rows(monkeypatch):
    gateway = _patch_session(monkeypatch, _FakeGateway())
    result = session_activity.list_subagents(_fake_agent())
    assert result == {
        "items": [{
            "id": "sub-1", "name": "Researcher", "status": "working",
            "role": "research", "updated_at": None,
        }],
        "status": {"sub-1": "working"},
    }
    assert gateway.calls[-1] == (
        "subagents.status",
        {"path_params": None, "body": None, "query": {"agent_id": "sub-1"}},
    )


def test_v15_list_subagents_reads_active_recent_and_nested_status(monkeypatch):
    class _LiveGateway:
        def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
            if method == "subagents.list":
                return {
                    "scope": "descendants",
                    "active": [],
                    "recent": [{
                        "agent_id": "11216195-a58e-40ab-8fc4-10ab6667a924",
                        "status": "errored", "created_at": "1", "completed_at": "2",
                    }],
                }
            if method == "subagents.status":
                assert query == {"agent_id": "11216195-a58e-40ab-8fc4-10ab6667a924"}
                return {"scope": "descendants", "row": {"status": "errored"}}
            raise AssertionError(method)

    _patch_session(monkeypatch, _LiveGateway())
    result = session_activity.list_subagents(_fake_agent())
    assert result["items"] == [{
        "id": "11216195-a58e-40ab-8fc4-10ab6667a924",
        "name": "11216195", "status": "errored", "role": "",
        "updated_at": "2",
    }]
    assert result["status"] == {"11216195-a58e-40ab-8fc4-10ab6667a924": "errored"}


def test_v15_native_activity_route_returns_timeline(nc_client, admin_headers, nc_agent, monkeypatch):
    captured: dict = {}

    def fake_activity(agent, limit=30):
        captured["agent_id"] = agent.id
        captured["limit"] = limit
        return [{
            "id": "evt-1", "title": "活动", "summary": "",
            "status": "done", "timestamp": 1, "goal_id": None,
        }]

    monkeypatch.setattr(session_activity, "list_activity", fake_activity)
    monkeypatch.setattr(session_activity, "list_subagents", lambda agent: {"items": [], "status": {}})
    res = nc_client.get(
        f"/api/agents/{nc_agent['id']}/native-activity?limit=7",
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert captured == {"agent_id": nc_agent["id"], "limit": 7}
    body = res.json()["data"]
    assert body["activity"][0]["id"] == "evt-1"
    assert body["subagents"] == {"items": [], "status": {}}


def test_v15_list_goals_normalizes_rows(monkeypatch):
    _patch_session(monkeypatch, _FakeGateway())
    goals = session_activity.list_goals(_fake_agent())
    assert goals == [{
        "id": "goal-1", "title": "每日简报", "subtitle": "每天 9 点",
        "status": "active", "schedule": "daily@09:00", "updated_at": 1765600000000,
    }]


def test_v15_delete_goal_passes_path_params(monkeypatch):
    gateway = _patch_session(monkeypatch, _FakeGateway())
    session_activity.delete_goal(_fake_agent(), "goal-1")
    assert gateway.calls[-1] == (
        "goals.delete", {"path_params": {"id": "goal-1"}, "body": None, "query": None},
    )


def test_v15_native_goals_list_and_delete(nc_client, admin_headers, nc_agent, monkeypatch):
    monkeypatch.setattr(session_activity, "list_goals", lambda agent: [{
        "id": "goal-1", "title": "每日简报", "subtitle": "", "status": "active",
        "schedule": "daily", "updated_at": 1,
    }])
    res = nc_client.get(f"/api/agents/{nc_agent['id']}/native-goals", headers=admin_headers)
    assert res.status_code == 200, res.text
    assert res.json()["data"][0]["id"] == "goal-1"

    calls: list[tuple] = []
    monkeypatch.setattr(
        session_activity, "delete_goal",
        lambda agent, goal_id: calls.append((agent.id, goal_id)) or {"ok": True},
    )
    deleted = nc_client.delete(
        f"/api/agents/{nc_agent['id']}/native-goals/goal-1",
        headers=admin_headers,
    )
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["data"]["id"] == "goal-1"
    assert deleted.json()["data"]["deleted"] is True
    assert calls == [(nc_agent["id"], "goal-1")]


def test_v15_native_routes_require_admin_auth(nc_client):
    assert nc_client.get("/api/agents/1/native-goals").status_code == 401
    assert nc_client.get("/api/agents/1/native-activity").status_code == 401
    assert nc_client.delete("/api/agents/1/native-goals/goal-1").status_code == 401
