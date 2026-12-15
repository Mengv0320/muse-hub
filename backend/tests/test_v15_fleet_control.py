"""Tests for the admin fleet control endpoints."""

import contextlib
import json
import types
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.routes import fleet_control
from app.services import fleet_control_service
from app.services.muse_direct import fleet_control as gateway_control


@pytest.fixture()
def fleet_client(client):
    """Mount only the fleet control router on a local app backed by the test DB."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(fleet_control.router)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def direct_agent(agent_factory):
    """Create one logged-in Muse direct agent."""
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fleet-test-cookie")


@pytest.fixture()
def member_headers(client):
    """Create a member account and return its bearer headers."""
    from app.core.db import SessionLocal
    from app.core.security import hash_password
    from app.models import User

    username = f"fleet-member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-test-password"), role="member"))
        db.commit()
    response = client.post("/api/auth/login", json={"username": username, "password": "member-test-password"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


class _FakeGateway:
    """Records gateway calls without any network access."""

    def __init__(self):
        self.calls = []
        self.html = b"<html><body>space</body></html>"

    def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append({"route": route, "path_params": path_params, "body": body})
        return {"ok": True, "route": route}

    def request(self, route, path_params=None, body=None, query=None, timeout=None):
        self.calls.append({"route": route, "path_params": path_params, "body": body})
        return self.html


@pytest.fixture()
def fake_gateway(monkeypatch):
    """Replace the Muse transport session with an in-memory gateway."""
    gateway = _FakeGateway()

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield gateway

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    return gateway


def test_control_overview_isolates_section_failure(fleet_client, direct_agent, admin_headers, monkeypatch):
    sections = {
        "model": lambda _agent: {"model": "claude-opus-4-6"},
        "skills": lambda _agent: (_ for _ in ()).throw(RuntimeError("skills down")),
        "connectors": lambda _agent: [],
        "egress": lambda _agent: {"permissions": {"hitl": True}},
        "spaces": lambda _agent: [],
    }
    monkeypatch.setattr(fleet_control_service, "_OVERVIEW_SECTIONS", sections)
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/control-overview", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["model"]["data"] == {"model": "claude-opus-4-6"}
    assert body["skills"]["data"] is None and body["skills"]["error"]
    assert body["egress"]["data"] == {"permissions": {"hitl": True}}
    assert body["ok"] is False


def test_control_overview_uses_distinct_gateway_slots(monkeypatch):
    seen = []

    def recorder(name):
        def fake(agent, **kwargs):
            seen.append(kwargs.get("slot"))
            return {}

        return fake

    for name in ("get_model", "list_skills", "list_connectors", "get_egress_overview", "list_spaces"):
        monkeypatch.setattr(gateway_control, name, recorder(name))
    dummy = types.SimpleNamespace(id=1, handle="dummy", display_name="Dummy")
    monkeypatch.setattr(fleet_control_service, "snapshot_agent", lambda agent: agent)
    monkeypatch.setattr(fleet_control_service.workspace_service, "get_direct_agent", lambda _db, _id: dummy)

    assert fleet_control_service.get_control_overview(None, 1)["ok"] is True
    assert len(seen) == 5 and len(set(seen)) == 5
    assert all(slot and slot.startswith("fleet-overview-") for slot in seen)


def test_update_model_forwards_selected_model(fleet_client, direct_agent, admin_headers, monkeypatch):
    seen = {}

    def fake_set_model(agent, model):
        seen.update(agent_id=agent.id, model=model)
        return {"model": model, "changed": True}

    monkeypatch.setattr(gateway_control, "set_model", fake_set_model)
    response = fleet_client.post(
        f"/api/agents/{direct_agent['id']}/model", json={"model": "gpt-5.1"}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["model"] == "gpt-5.1"
    assert seen == {"agent_id": direct_agent["id"], "model": "gpt-5.1"}


def test_toggle_skill_requires_admin_and_forwards_flag(fleet_client, direct_agent, admin_headers, member_headers, monkeypatch):
    seen = {}

    def fake_set_skill(agent, skill_id, disabled):
        seen.update(agent_id=agent.id, skill_id=skill_id, disabled=disabled)
        return {"skill_id": skill_id, "disabled": disabled}

    monkeypatch.setattr(gateway_control, "set_skill_disabled", fake_set_skill)
    path = f"/api/agents/{direct_agent['id']}/skills/web-search"
    assert fleet_client.post(path, json={"disabled": True}).status_code in (401, 403)
    assert fleet_client.post(path, json={"disabled": True}, headers=member_headers).status_code == 403
    response = fleet_client.post(path, json={"disabled": True}, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert seen == {"agent_id": direct_agent["id"], "skill_id": "web-search", "disabled": True}
    assert fleet_client.post(path, json={}, headers=admin_headers).status_code == 422


def test_reconnect_connector_picks_account_route(fleet_client, direct_agent, admin_headers, fake_gateway):
    path = f"/api/agents/{direct_agent['id']}/connectors/slack/reconnect"
    response = fleet_client.post(path, json={"account_id": "acc-1"}, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert fake_gateway.calls[-1]["route"] == "connectors.accounts_reconnect"
    assert fake_gateway.calls[-1]["path_params"] == {"id": "slack", "account_id": "acc-1"}
    assert fleet_client.post(path, headers=admin_headers).status_code == 200
    assert fake_gateway.calls[-1]["route"] == "connectors.reconnect"
    assert fake_gateway.calls[-1]["path_params"] == {"id": "slack"}


def test_export_space_rejects_invalid_slug(fleet_client, direct_agent, admin_headers, fake_gateway):
    from app.core.exceptions import AppError

    base = f"/api/agents/{direct_agent['id']}/spaces"
    for slug in ("bad.slug", "a" * 121, "bad..slug"):
        response = fleet_client.get(f"{base}/{slug}/export", headers=admin_headers)
        assert response.status_code == 400, (slug, response.text)
    with pytest.raises(AppError):
        gateway_control.export_space_html(None, "../etc")
    assert fake_gateway.calls == []


def test_export_space_returns_sandboxed_html(fleet_client, direct_agent, admin_headers, fake_gateway):
    response = fleet_client.get(
        f"/api/agents/{direct_agent['id']}/spaces/team-notes_01/export", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-security-policy"] == "sandbox"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-type"].startswith("text/html")
    assert b"space" in response.content
    assert fake_gateway.calls[-1]["route"] == "spaces.export_html"
    assert fake_gateway.calls[-1]["path_params"] == {"slug": "team-notes_01"}


def test_update_egress_hitl_whitelists_fields(fleet_client, direct_agent, admin_headers, monkeypatch):
    seen = {}

    def fake_update(_agent, payload):
        seen.update(payload)
        return {"ok": True, **payload}

    monkeypatch.setattr(gateway_control, "update_egress_hitl", fake_update)
    path = f"/api/agents/{direct_agent['id']}/egress-hitl"
    response = fleet_client.patch(path, json={"enabled": True, "mode": "strict"}, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert seen == {"enabled": True, "mode": "strict"}
    assert fleet_client.patch(path, json={"enabled": True, "evil": 1}, headers=admin_headers).status_code == 422


def test_fleet_emails_aggregates_inboxes_concurrently(fleet_client, agent_factory, admin_headers, monkeypatch):
    first = agent_factory(handle=f"fleet-mail-a-{uuid.uuid4().hex[:6]}", transport="muse_direct", muse_cookie="hatch_sess=a")
    second = agent_factory(handle=f"fleet-mail-b-{uuid.uuid4().hex[:6]}", transport="muse_direct", muse_cookie="hatch_sess=b")

    def fake_inbox(agent):
        if agent.id == first["id"]:
            return {"mailbox": {"address": "one@muse.local"}, "threads": [{"id": "t1", "subject": "验证码 482913"}]}
        if agent.id == second["id"]:
            raise RuntimeError("mailbox offline")
        return {"mailbox": {"address": f"{agent.handle}@muse.local"}, "threads": []}

    monkeypatch.setattr(gateway_control, "get_email_inbox", fake_inbox)
    response = fleet_client.get("/api/fleet/emails", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    rows = {row["handle"]: row for row in body["emails"]}
    assert rows[first["handle"]]["address"] == "one@muse.local"
    assert rows[first["handle"]]["threads"][0]["subject"] == "验证码 482913"
    assert rows[second["handle"]]["error"] and rows[second["handle"]]["threads"] == []
    assert body["total"] == len(body["emails"]) >= 2


def test_fleet_emails_requires_admin(fleet_client, member_headers):
    assert fleet_client.get("/api/fleet/emails").status_code in (401, 403)
    assert fleet_client.get("/api/fleet/emails", headers=member_headers).status_code == 403


def test_email_thread_returns_messages(fleet_client, direct_agent, admin_headers, monkeypatch):
    def fake_thread(agent, thread_id):
        return [{"id": "m1", "from": "a@b.c", "to": agent.handle, "subject": "hi", "body": "code 482913", "created_at": None}]

    monkeypatch.setattr(gateway_control, "get_email_thread", fake_thread)
    path = f"/api/agents/{direct_agent['id']}/emails/threads/thread-1"
    response = fleet_client.get(path, headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"][0]["body"] == "code 482913"


def test_email_thread_uses_path_params_and_parses_meta_fields(monkeypatch):
    recorded = {}

    class _EmailGateway:
        def call_json(self, route, path_params=None, body=None, timeout=None):
            recorded.update(route=route, path_params=path_params, body=body)
            return {
                "messages": [{
                    "id": "m9",
                    "header_from": "bot@muse.ai",
                    "header_from_name": "Muse",
                    "header_to": ["owner@example.com"],
                    "subject": "登录验证码",
                    "text_body": "你的验证码是 654321",
                    "date": "Fri, 04 Dec 2026 04:52:27 -0800",
                }]
            }

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield _EmailGateway()

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    rows = gateway_control.get_email_thread(object(), "1474943129043495")
    assert recorded == {"route": "email.threads.get", "path_params": {"thread_id": "1474943129043495"}, "body": None}
    assert rows[0]["from"] == "Muse <bot@muse.ai>"
    assert rows[0]["to"] == "owner@example.com"
    assert rows[0]["body"] == "你的验证码是 654321"
    thread = gateway_control._normalize_thread({
        "id": "1474943129043495",
        "subject": "邮箱打通啦",
        "last_message": {"header_from": "bot@muse.ai", "preview": "你好！", "date": "Fri"},
    })
    assert thread["from"] == "bot@muse.ai" and thread["snippet"] == "你好！" and thread["updated_at"] == "Fri"


def test_retired_skills_route_reports_clear_message(monkeypatch):
    from app.core.exceptions import AppError
    from app.services import fleet_control_service

    class _GatewayError(Exception):
        status = 404

    class _RetiredGateway:
        def call_json(self, route, path_params=None, body=None, timeout=None):
            raise RuntimeError("Meta Muse 通信失败") from _GatewayError("route not found")

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield _RetiredGateway()

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    with pytest.raises(AppError) as exc_info:
        gateway_control.list_skills(object())
    assert "route not found" in exc_info.value.detail
    section = fleet_control_service._section_result(gateway_control.list_skills, object())
    assert section["data"] is None and "技能接口" in section["error"]


def test_model_and_connector_normalizers_follow_meta_fields():
    model = gateway_control._normalize_model({
        "selected_model": "auto/auto", "default_model": "auto/auto", "display_name": "Auto",
        "available_models": [{"id": "auto/auto", "display_name": "Auto", "context_window_tokens": 350000}],
    })
    assert model["selected"] == "auto/auto" and model["display_name"] == "Auto"
    assert model["available"][0]["id"] == "auto/auto"
    connected = gateway_control._normalize_connector({"id": "gmail", "name": "Gmail", "state": "connected"})
    reauth = gateway_control._normalize_connector({"id": "slack", "name": "Slack", "state": "disconnected", "needs_reauth": True})
    assert connected["connected"] is True and connected["status"] == "connected"
    assert reauth["connected"] is False and reauth["needs_reauth"] is True
    assert connected["transport"] == "native"
    assert gateway_control._normalize_connector({"id": "x", "transport": "mcp"})["transport"] == "mcp"
    assert gateway_control._normalize_connector({"id": "y", "server_url": "https://mcp.example"})["transport"] == "mcp"


def test_egress_overview_summarizes_permissions_and_truncates_history(monkeypatch):
    huge_text = "x" * 5000
    permissions = {
        "settings": {"connector_default": "ask", "network_default": "allow", "hitl_mode": "standard"},
        "network_rules": [{"host": f"host{i}.example.com"} for i in range(200)],
        "scoped": {f"scope-{i}": {"payload": huge_text} for i in range(50)},
        "mitm": {"enabled": False, "certs": [huge_text]},
    }
    history = [
        {
            "id": f"ap-{i}",
            "created_at": f"2026-12-14T10:{i % 60:02d}:00Z",
            "action": "network.request",
            "target": f"api{i}.example.com",
            "decision": "allowed" if i % 2 == 0 else "denied",
            "summary": "说明" * 200,
            "payload": {"dump": huge_text},
        }
        for i in range(100)
    ]

    class _Gateway:
        def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
            return permissions if route == "egress.permissions" else {"history": history}

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield _Gateway()

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    result = gateway_control.get_egress_overview(object())
    encoded = json.dumps(result, ensure_ascii=False)

    assert "x" * 5000 not in encoded
    assert all(not isinstance(value, (dict, list)) for value in result["permissions"].values())
    assert result["permissions"]["connector_default"] == "ask"
    assert result["permissions"]["network_rules"] == 200
    assert result["history_total"] == 100
    assert len(result["history"]) == 20
    assert set(result["history"][0]) == {"time", "action", "target", "decision", "note"}
    assert all(isinstance(v, str) and len(v) <= 120 for row in result["history"] for v in row.values())
    assert result["errors"] == {}


def test_egress_overview_keeps_degradation_keys_on_partial_failure(monkeypatch):
    class _Gateway:
        def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
            if route == "egress.permissions":
                return {"enabled": True}
            raise RuntimeError("history down")

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield _Gateway()

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    result = gateway_control.get_egress_overview(object())
    assert result["permissions"] == {"enabled": True}
    assert result["history"] == []
    assert result["errors"]["history"]
    assert "permissions" not in result["errors"]


def test_egress_overview_retries_once_on_closed_websocket(monkeypatch):
    class WebSocketClosed(Exception):
        pass

    attempts = {"permissions": 0, "history": 0}

    class _Gateway:
        def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
            key = "permissions" if route == "egress.permissions" else "history"
            attempts[key] += 1
            if route == "egress.permissions":
                return {"enabled": True}
            if attempts[key] == 1:
                raise WebSocketClosed("socket closed")
            return {"history": [{"id": "ap-1", "action": "network.request", "decision": "allowed"}]}

    sessions = []

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        sessions.append(_Gateway())
        yield sessions[-1]

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    result = gateway_control.get_egress_overview(object())

    assert attempts == {"permissions": 1, "history": 2}
    assert len(sessions) == 3
    assert result["history_total"] == 1
    assert result["errors"] == {}


def test_egress_overview_does_not_retry_business_errors(monkeypatch):
    attempts = {"history": 0}

    class _Gateway:
        def call_json(self, route, path_params=None, body=None, query=None, timeout=None):
            if route == "egress.permissions":
                return {"enabled": True}
            attempts["history"] += 1
            raise RuntimeError("history down")

    @contextlib.contextmanager
    def fake_session(_agent, **_kwargs):
        yield _Gateway()

    monkeypatch.setattr(gateway_control, "_session", fake_session)
    result = gateway_control.get_egress_overview(object())

    assert attempts["history"] == 1
    assert result["history"] == []
    assert result["errors"]["history"]


def test_retired_skills_does_not_mark_healthy_overview_as_failed(
    fleet_client, direct_agent, admin_headers, monkeypatch
):
    from app.core.exceptions import AppError

    sections = {
        "model": lambda _agent: {"model": "auto/auto"},
        "skills": lambda _agent: (_ for _ in ()).throw(AppError(gateway_control._SKILLS_UNAVAILABLE, 404)),
        "connectors": lambda _agent: [],
        "egress": lambda _agent: {"permissions": {}, "history": [], "errors": {}},
        "spaces": lambda _agent: [],
    }
    monkeypatch.setattr(fleet_control_service, "_OVERVIEW_SECTIONS", sections)
    response = fleet_client.get(f"/api/agents/{direct_agent['id']}/control-overview", headers=admin_headers)
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["skills"]["unsupported"] is True
    assert body["ok"] is True
