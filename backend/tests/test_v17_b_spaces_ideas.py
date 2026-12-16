"""Tests for the interactive Space sandbox, idea cards and goal follow-ups."""

import contextlib
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.security import hash_password
from app.models import User
from app.services.muse_direct import spaces_ideas

CSP = (
    "default-src 'none'; "
    "script-src 'unsafe-inline' 'unsafe-eval' 'self'; "
    "style-src 'unsafe-inline' 'self'; "
    "img-src data: blob: 'self'; "
    "connect-src 'none'; "
    "frame-ancestors 'self'"
)


class V17FakeGateway:
    """Gateway double keyed by method, with optional failing methods."""

    def __init__(self, json_by_method=None, raw=b"", fail_methods=()):
        self.calls: list[tuple[str, dict]] = []
        self.json_by_method = json_by_method or {}
        self.raw = raw
        self.fail_methods = set(fail_methods)

    def _record(self, method, path_params, body, query):
        self.calls.append(
            (method, {"path_params": path_params or {}, "body": body or {}, "query": query or {}})
        )

    def call_json(self, method, path_params=None, body=None, query=None, timeout=None):
        self._record(method, path_params, body, query)
        if method in self.fail_methods:
            raise RuntimeError(f"{method} offline")
        value = self.json_by_method.get(method, {})
        if isinstance(value, Exception):
            raise value
        return value

    def request(self, method, path_params=None, body=None, query=None, timeout=None):
        self._record(method, path_params, body, query)
        if method in self.fail_methods:
            raise RuntimeError(f"{method} offline")
        value = self.json_by_method.get(method, self.raw)
        if isinstance(value, Exception):
            raise value
        return value

    def methods(self) -> list[str]:
        """Return the gateway methods in call order."""
        return [method for method, _payload in self.calls]


@contextlib.contextmanager
def _session_ctx(gateway):
    yield gateway


def _patch_gateway(monkeypatch, default=None, by_agent=None):
    """Replace the module session with per-agent gateway doubles."""
    gateway = default or V17FakeGateway()
    mapping = by_agent or {}

    def _session(agent=None, **_kwargs):
        return _session_ctx(mapping.get(getattr(agent, "id", None), gateway))

    monkeypatch.setattr(spaces_ideas, "_session", _session)
    return gateway


@pytest.fixture()
def v17_client(client, admin_headers):
    """Mount only Subagent B's router on a local app against the shared test DB."""
    assert admin_headers
    app = FastAPI()
    register_exception_handlers(app)
    from app.routes import spaces_ideas as routes

    app.include_router(routes.router)
    with TestClient(app) as local_client:
        yield local_client


@pytest.fixture()
def v17_agent(agent_factory):
    return agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-123")


def _member_headers(client):
    username = f"member-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        db.add(User(username=username, password_hash=hash_password("member-password"), role="member"))
        db.commit()
    login = client.post("/api/auth/login", json={"username": username, "password": "member-password"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


def _calls(gateway, method):
    """Return only the recorded payloads of one gateway method."""
    return [payload for name, payload in gateway.calls if name == method]


def test_v17_render_returns_strict_csp_and_nosniff(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(monkeypatch, V17FakeGateway(raw=b"<html><body>hello</body></html>"))
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/demo-space/render", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert "hello" in response.text
    assert response.headers["content-security-policy"] == CSP
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "allow-same-origin" not in response.headers["content-security-policy"]
    assert _calls(gateway, "spaces.cvm.render")[0]["path_params"] == {"slug": "demo-space"}


def test_v17_render_rejects_invalid_slug(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(monkeypatch)
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/bad%20slug/render", headers=admin_headers
    )
    assert response.status_code == 400, response.text
    assert gateway.calls == []


def test_v17_render_falls_back_to_static_export(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch,
        V17FakeGateway(
            json_by_method={"spaces.cvm.render": b"", "spaces.export_html": b"<html>export</html>"}
        ),
    )
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/demo-space/render", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert "export" in response.text
    assert gateway.methods() == ["spaces.cvm.render", "spaces.export_html"]


def test_v17_asset_proxies_with_sandbox_headers(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(monkeypatch, V17FakeGateway(raw=b"console.log(1)"))
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/demo-space/assets/app.js", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.text == "console.log(1)"
    assert response.headers["content-type"].startswith("text/javascript")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert _calls(gateway, "spaces.cvm.get")[0]["path_params"] == {
        "slug": "demo-space",
        "*subpath": "app.js",
    }


@pytest.mark.parametrize("bad_path", ["..%2Fetc%2Fpasswd", "a%00b", "%2E%2E/secret.txt", "..%5Cwin.ini"])
def test_v17_asset_rejects_traversal(v17_client, v17_agent, admin_headers, monkeypatch, bad_path):
    gateway = _patch_gateway(monkeypatch)
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/demo-space/assets/{bad_path}", headers=admin_headers
    )
    assert response.status_code == 400, response.text
    assert gateway.calls == []


SECTIONS = {
    "sections": [
        {
            "title": "晨间灵感",
            "cards": [
                {"id": "card-1", "title": "选题", "summary": "摘要", "prompt": "写点东西", "layout": "wide"}
            ],
        },
        {"title": "深度工作", "cards": [{"ideaCardId": "card-2", "name": "复盘", "description": "回看昨天"}]},
    ]
}


def test_v17_fleet_idea_cards_flatten_sections(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch, V17FakeGateway(json_by_method={"api.idea-cards.list": SECTIONS})
    )
    response = v17_client.get(
        "/api/fleet/idea-cards", params={"agent_id": v17_agent["id"]}, headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["count"] == 2
    assert [row["id"] for row in data["items"]] == ["card-1", "card-2"]
    first = data["items"][0]
    assert first["section_title"] == "晨间灵感"
    assert first["prompt"] == "写点东西"
    assert first["agent_id"] == v17_agent["id"]
    assert gateway.methods() == ["api.idea-cards.list"]


def test_v17_fleet_idea_cards_isolate_offline_agent(
    v17_client, agent_factory, admin_headers, monkeypatch
):
    healthy = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-1")
    offline = agent_factory(transport="muse_direct", muse_cookie="hatch_sess=fake-cookie-2")
    good = V17FakeGateway(json_by_method={"api.idea-cards.list": SECTIONS})
    bad = V17FakeGateway(fail_methods={"api.idea-cards.list"})
    _patch_gateway(
        monkeypatch,
        V17FakeGateway(),
        {healthy["id"]: good, offline["id"]: bad},
    )
    response = v17_client.get("/api/fleet/idea-cards", headers=admin_headers)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["count"] == 2
    assert {row["agent_id"] for row in data["items"]} == {healthy["id"]}
    assert [row["agent_id"] for row in data["failed"]] == [offline["id"]]


def test_v17_idea_card_execute_uses_path_params(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch, V17FakeGateway(json_by_method={"api.idea-cards.execute": {"started": True}})
    )
    response = v17_client.post(
        f"/api/agents/{v17_agent['id']}/idea-cards/card-9/execute", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["result"] == {"started": True}
    assert _calls(gateway, "api.idea-cards.execute")[0]["path_params"] == {"ideaCardId": "card-9"}


def test_v17_goal_update_whitelists_fields(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch, V17FakeGateway(json_by_method={"goals.update": {"paused": True}})
    )
    response = v17_client.patch(
        f"/api/agents/{v17_agent['id']}/goals/goal-1",
        json={"title": "新标题", "paused": True},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    payload = _calls(gateway, "goals.update")[0]
    assert payload["path_params"] == {"id": "goal-1"}
    assert payload["body"] == {"title": "新标题", "paused": True}


def test_v17_goal_update_rejects_unknown_field(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(monkeypatch)
    response = v17_client.patch(
        f"/api/agents/{v17_agent['id']}/goals/goal-1", json={"evil": 1}, headers=admin_headers
    )
    assert response.status_code == 422, response.text
    assert gateway.calls == []


def test_v17_goal_suggestion_decision_uses_path_params(
    v17_client, v17_agent, admin_headers, monkeypatch
):
    gateway = _patch_gateway(
        monkeypatch, V17FakeGateway(json_by_method={"goals.suggestions.decide": {"accepted": True}})
    )
    response = v17_client.post(
        f"/api/agents/{v17_agent['id']}/goals/goal-1/suggestions/sug-1/decision",
        json={"decision": "dismiss"},
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    payload = _calls(gateway, "goals.suggestions.decide")[0]
    assert payload["path_params"] == {"goal_id": "goal-1", "suggestion_id": "sug-1"}
    assert payload["body"] == {"decision": "dismiss"}


def test_v17_goal_actions_normalizes_rows(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch,
        V17FakeGateway(
            json_by_method={
                "activity.goal_actions": {"actions": [{"id": "a1"}, "bad", {"id": "a2"}]}
            }
        ),
    )
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/goals/goal-1/actions", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["items"] == [{"id": "a1"}, {"id": "a2"}]
    assert _calls(gateway, "activity.goal_actions")[0]["path_params"] == {"goal_id": "goal-1"}


def test_v17_invalid_decision_returns_400(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(monkeypatch)
    response = v17_client.post(
        f"/api/agents/{v17_agent['id']}/goals/goal-1/suggestions/sug-1/decision",
        json={"decision": "maybe"},
        headers=admin_headers,
    )
    assert response.status_code == 400, response.text
    assert gateway.calls == []


def test_v17_side_chat_read_and_save(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch,
        V17FakeGateway(json_by_method={"spaces.side_chat.get": {"messages": []}}),
    )
    base = f"/api/agents/{v17_agent['id']}/spaces/space-1/side-chat"
    read = v17_client.get(base, headers=admin_headers)
    assert read.status_code == 200, read.text
    assert read.json()["data"]["side_chat"] == {"messages": []}
    saved = v17_client.put(base, json={"side_chat": {"note": "hi"}}, headers=admin_headers)
    assert saved.status_code == 200, saved.text
    assert _calls(gateway, "spaces.side_chat.set")[0]["body"] == {"note": "hi"}
    assert _calls(gateway, "spaces.side_chat.get")[0]["path_params"] == {"space_id": "space-1"}


def test_v17_goal_detail_exposes_suggestions(v17_client, v17_agent, admin_headers, monkeypatch):
    goal = {"id": "goal-1", "title": "长期目标", "suggestions": [{"id": "sug-1", "text": "拆分下一步"}]}
    _patch_gateway(monkeypatch, V17FakeGateway(json_by_method={"goals.get": goal}))
    response = v17_client.get(f"/api/agents/{v17_agent['id']}/goals/goal-1", headers=admin_headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"]["goal"]["suggestions"][0]["id"] == "sug-1"


def test_v17_space_debug_survives_partial_failure(v17_client, v17_agent, admin_headers, monkeypatch):
    gateway = _patch_gateway(
        monkeypatch,
        V17FakeGateway(
            json_by_method={
                "spaces.debug.summary": {"nodes": 3},
                "spaces.debug.log": RuntimeError("log offline"),
                "spaces.debug.invocations": {"invocations": [{"name": "read"}]},
            }
        ),
    )
    response = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/demo-space/debug", headers=admin_headers
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["summary"] == {"nodes": 3}
    assert data["log"] == {}
    assert data["invocations"] == [{"name": "read"}]
    assert gateway.methods() == [
        "spaces.debug.summary",
        "spaces.debug.log",
        "spaces.debug.invocations",
    ]


def test_v17_requires_admin(v17_client, v17_agent, client, monkeypatch):
    _patch_gateway(monkeypatch)
    anonymous = v17_client.get(f"/api/agents/{v17_agent['id']}/spaces/demo-space/render")
    assert anonymous.status_code == 401, anonymous.text
    member = _member_headers(client)
    denied = v17_client.get(
        f"/api/agents/{v17_agent['id']}/spaces/demo-space/render", headers=member
    )
    assert denied.status_code == 403, denied.text
